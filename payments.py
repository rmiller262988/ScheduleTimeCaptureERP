import logging

import stripe
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from audit import record_audit_event
from billing_service import get_subscription_record, record_webhook_event, upsert_subscription_record
from config import settings
from db_session import get_session_factory

logger = logging.getLogger(__name__)
router = APIRouter()


class CheckoutSessionRequest(BaseModel):
    price_id: str | None = None
    quantity: int = Field(default=1, ge=1)
    customer_email: str | None = None
    success_url: str | None = None
    cancel_url: str | None = None


class CheckoutSessionResponse(BaseModel):
    session_id: str
    url: str | None = None


def _session_value(session, key: str):
    if isinstance(session, dict):
        return session.get(key)
    return getattr(session, key, None)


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


@router.post("/checkout-session", response_model=CheckoutSessionResponse)
def create_checkout_session(payload: CheckoutSessionRequest):
    if not settings.STRIPE_SECRET_KEY:
        raise HTTPException(status_code=500, detail="Stripe is not configured")

    price_id = payload.price_id or settings.STRIPE_PRICE_ID
    if not price_id:
        raise HTTPException(status_code=400, detail="price_id is required")

    stripe.api_key = settings.STRIPE_SECRET_KEY
    success_url = payload.success_url or f"{settings.APP_BASE_URL}/billing/success"
    cancel_url = payload.cancel_url or f"{settings.APP_BASE_URL}/billing/cancel"

    try:
        session = stripe.checkout.Session.create(
            mode="subscription",
            line_items=[{"price": price_id, "quantity": payload.quantity}],
            success_url=success_url,
            cancel_url=cancel_url,
            customer_email=payload.customer_email,
        )
    except stripe.error.StripeError as exc:
        logger.exception("stripe_checkout_session_failed")
        detail = getattr(exc, "user_message", None) or str(exc)
        raise HTTPException(status_code=502, detail=detail) from exc

    session_id = _session_value(session, "id") or ""
    _audit(
        action="payments.checkout_session.create",
        entity="stripe_checkout_session",
        entity_id=session_id,
        metadata={"price_id": price_id, "quantity": payload.quantity},
    )

    return CheckoutSessionResponse(
        session_id=session_id,
        url=_session_value(session, "url"),
    )


@router.post("/webhook")
async def stripe_webhook(request: Request):
    payload = await request.body()
    signature = request.headers.get("stripe-signature")

    if not settings.STRIPE_WEBHOOK_SECRET:
        return {"received": True, "warning": "stripe_webhook_secret_not_configured"}

    if not signature:
        raise HTTPException(status_code=400, detail="Missing stripe-signature header")

    try:
        event = stripe.Webhook.construct_event(payload, signature, settings.STRIPE_WEBHOOK_SECRET)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid payload") from exc
    except stripe.error.SignatureVerificationError as exc:
        raise HTTPException(status_code=400, detail="Invalid signature") from exc

    # stripe-python v5+ returns a StripeObject, not a plain dict.
    def _event_get(key: str):
        return event.get(key) if isinstance(event, dict) else getattr(event, key, None)

    event_type = _event_get("type")
    event_id = _event_get("id")

    if event_id:
        is_new = record_webhook_event(event_id=event_id, event_type=event_type)
        if not is_new:
            logger.info("stripe_webhook_duplicate event_id=%s type=%s", event_id, event_type)
            return {"received": True, "duplicate": True, "event_id": event_id, "type": event_type}

    if isinstance(event, dict):
        data_object = event.get("data", {}).get("object", {})
    else:
        data_object = getattr(getattr(event, "data", None), "object", {}) or {}

    persistence = None
    if event_type in {
        "checkout.session.completed",
        "customer.subscription.created",
        "customer.subscription.updated",
        "customer.subscription.deleted",
    }:
        subscription_id = data_object.get("subscription") or data_object.get("id")
        customer_id = data_object.get("customer")
        status = data_object.get("status")
        plan = (
            data_object.get("plan", {}).get("id")
            if isinstance(data_object.get("plan"), dict)
            else None
        )

        if subscription_id:
            persistence = upsert_subscription_record(
                subscription_id=subscription_id,
                customer_id=customer_id,
                status=status or "active",
                plan=plan,
                tenant_id=data_object.get("client_reference_id"),
            )

    logger.info("stripe_webhook_received type=%s", event_type)
    _audit(
        action="payments.webhook.received",
        entity="stripe_event",
        entity_id=event_id,
        metadata={"event_type": event_type, "subscription_id": data_object.get("subscription") or data_object.get("id")},
    )
    return {"received": True, "type": event_type, "persistence": persistence}


@router.get("/subscription/{subscription_id}")
def get_subscription(subscription_id: str):
    record = get_subscription_record(subscription_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Subscription not found")
    return record