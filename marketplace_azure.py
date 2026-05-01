"""Azure Marketplace SaaS Fulfillment API integration.

Implements the three-step publisher flow:
  1. Landing page — resolve a marketplace token into a subscription.
  2. Activate   — confirm the subscription after provisioning.
  3. Webhook    — receive lifecycle notifications from Microsoft.

Docs: https://learn.microsoft.com/en-us/azure/marketplace/partner-center-portal/pc-saas-fulfillment-api-v2
"""

import hashlib
import hmac
import logging
from typing import Any

import httpx
from fastapi import APIRouter, Header, HTTPException, Query, Request
from pydantic import BaseModel

from audit import record_audit_event
from billing_service import upsert_subscription_record
from config import settings
from db_session import get_session_factory

logger = logging.getLogger(__name__)
router = APIRouter()

_FULFILLMENT_BASE = "https://marketplaceapi.microsoft.com/api/saas"
_FULFILLMENT_API_VERSION = "2018-08-31"
_AAD_TOKEN_URL = "https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
_MARKETPLACE_RESOURCE = "20e940b3-4c77-4b0b-9a53-9e16a1b010a7"  # fixed Azure Marketplace resource ID


def _audit(action: str, entity: str, entity_id: str | None = None, metadata: dict | None = None) -> None:
    session_factory = get_session_factory()
    with session_factory() as db:
        record_audit_event(
            db,
            actor="system",
            action=action,
            entity=entity,
            entity_id=entity_id,
            metadata=metadata,
        )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _get_aad_token() -> str:
    """Obtain a bearer token from Azure AD using client credentials."""
    if not all([
        settings.AZURE_MARKETPLACE_TENANT_ID,
        settings.AZURE_MARKETPLACE_CLIENT_ID,
        settings.AZURE_MARKETPLACE_CLIENT_SECRET,
    ]):
        raise HTTPException(status_code=500, detail="Azure Marketplace credentials are not configured")

    url = _AAD_TOKEN_URL.format(tenant_id=settings.AZURE_MARKETPLACE_TENANT_ID)
    response = httpx.post(
        url,
        data={
            "grant_type": "client_credentials",
            "client_id": settings.AZURE_MARKETPLACE_CLIENT_ID,
            "client_secret": settings.AZURE_MARKETPLACE_CLIENT_SECRET,
            "scope": f"{_MARKETPLACE_RESOURCE}/.default",
        },
        timeout=10,
    )
    if response.status_code != 200:
        logger.error("aad_token_failed status=%s body=%s", response.status_code, response.text)
        raise HTTPException(status_code=502, detail="Failed to obtain Azure AD token")

    return response.json()["access_token"]


def _fulfillment_headers() -> dict:
    token = _get_aad_token()
    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }


def _verify_webhook_signature(body: bytes, signature: str | None) -> None:
    """Validate the x-ms-signature HMAC-SHA256 header when a secret is configured."""
    if not settings.AZURE_MARKETPLACE_WEBHOOK_SECRET:
        return
    if not signature:
        raise HTTPException(status_code=400, detail="Missing x-ms-signature header")
    expected = hmac.new(
        settings.AZURE_MARKETPLACE_WEBHOOK_SECRET.encode(),
        body,
        hashlib.sha256,
    ).hexdigest()  # type: ignore[attr-defined]
    if not hmac.compare_digest(expected, signature):
        raise HTTPException(status_code=400, detail="Invalid webhook signature")


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class ResolveResponse(BaseModel):
    subscription_id: str
    subscription_name: str
    offer_id: str
    plan_id: str
    quantity: int | None = None
    purchaser_email: str | None = None


class ActivateRequest(BaseModel):
    plan_id: str
    quantity: int | None = None


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.get("/landing", response_model=ResolveResponse, summary="Resolve marketplace token")
def marketplace_landing(token: str = Query(..., description="Marketplace purchase token from Azure")):
    """Called when a customer is redirected to the publisher landing page after purchase.

    Resolves the opaque ``token`` into subscription details and stores the
    subscription in the local database in a ``pending_activation`` state.
    """
    headers = _fulfillment_headers()
    response = httpx.post(
        f"{_FULFILLMENT_BASE}/subscriptions/resolve",
        headers={**headers, "x-ms-marketplace-token": token},
        params={"api-version": _FULFILLMENT_API_VERSION},
        timeout=10,
    )
    if response.status_code != 200:
        logger.error("marketplace_resolve_failed status=%s body=%s", response.status_code, response.text)
        raise HTTPException(status_code=502, detail="Failed to resolve marketplace token")

    data: dict[str, Any] = response.json()
    subscription_id: str = data.get("id", "")
    plan_id: str = data.get("planId", "")
    offer_id: str = data.get("offerId", "")

    upsert_subscription_record(
        subscription_id=subscription_id,
        customer_id=data.get("purchaser", {}).get("emailId"),
        status="pending_activation",
        plan=plan_id,
    )
    _audit(
        action="marketplace.subscription.resolve",
        entity="subscription",
        entity_id=subscription_id,
        metadata={"offer_id": offer_id, "plan_id": plan_id},
    )

    return ResolveResponse(
        subscription_id=subscription_id,
        subscription_name=data.get("name", ""),
        offer_id=offer_id,
        plan_id=plan_id,
        quantity=data.get("quantity"),
        purchaser_email=data.get("purchaser", {}).get("emailId"),
    )


@router.post("/subscriptions/{subscription_id}/activate", status_code=200, summary="Activate subscription")
def activate_subscription(subscription_id: str, payload: ActivateRequest):
    """Activates the subscription after the publisher has provisioned the tenant.

    Must be called after the landing page resolves the token successfully.
    """
    headers = _fulfillment_headers()
    body = {"planId": payload.plan_id}
    if payload.quantity is not None:
        body["quantity"] = str(payload.quantity)

    response = httpx.post(
        f"{_FULFILLMENT_BASE}/subscriptions/{subscription_id}/activate",
        headers=headers,
        params={"api-version": _FULFILLMENT_API_VERSION},
        json=body,
        timeout=10,
    )
    if response.status_code not in (200, 202):
        logger.error(
            "marketplace_activate_failed subscription_id=%s status=%s body=%s",
            subscription_id,
            response.status_code,
            response.text,
        )
        raise HTTPException(status_code=502, detail="Failed to activate marketplace subscription")

    upsert_subscription_record(
        subscription_id=subscription_id,
        customer_id=None,
        status="active",
        plan=payload.plan_id,
    )
    _audit(
        action="marketplace.subscription.activate",
        entity="subscription",
        entity_id=subscription_id,
        metadata={"plan_id": payload.plan_id, "quantity": payload.quantity},
    )
    logger.info("marketplace_subscription_activated subscription_id=%s", subscription_id)
    return {"status": "activated", "subscription_id": subscription_id}


@router.post("/webhook", status_code=200, summary="Receive Microsoft lifecycle notifications")
async def marketplace_webhook(
    request: Request,
    x_ms_signature: str | None = Header(default=None, alias="x-ms-signature"),
):
    """Receives and processes lifecycle events from Microsoft:
    - Subscribed / Unsubscribed
    - SuspendSubscription / ReinstateSubscription
    - ChangePlan / ChangeQuantity
    - Renew
    """
    body = await request.body()
    _verify_webhook_signature(body, x_ms_signature)

    try:
        event: dict[str, Any] = await request.json()
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON payload") from exc

    action: str = event.get("action", "").lower()
    subscription_id: str = event.get("subscriptionId", "")
    plan_id: str = event.get("planId", event.get("offeredPlanId", ""))

    logger.info(
        "marketplace_webhook_received action=%s subscription_id=%s",
        action,
        subscription_id,
    )

    status_map = {
        "subscribed": "active",
        "unsubscribed": "cancelled",
        "suspendsubscription": "suspended",
        "reinstatesubscription": "active",
        "changeplan": "active",
        "changequantity": "active",
        "renew": "active",
    }

    new_status = status_map.get(action)
    if new_status and subscription_id:
        upsert_subscription_record(
            subscription_id=subscription_id,
            customer_id=None,
            status=new_status,
            plan=plan_id or None,
        )
        _audit(
            action="marketplace.webhook.lifecycle",
            entity="subscription",
            entity_id=subscription_id,
            metadata={"action": action, "status": new_status, "plan_id": plan_id or None},
        )

    return {"received": True, "action": action}
