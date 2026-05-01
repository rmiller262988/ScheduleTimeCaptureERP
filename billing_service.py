import json
import logging
from datetime import datetime, timezone
from functools import lru_cache

from sqlalchemy.exc import IntegrityError

from config import settings
from db_base import Base
from db_models import StripeWebhookEvent, Subscription
from db_session import get_engine, get_session_factory

logger = logging.getLogger(__name__)

_CACHE_KEY_PREFIX = "sub:"


# ---------------------------------------------------------------------------
# Redis helpers
# ---------------------------------------------------------------------------

def _get_redis_client():
    """Return a Redis client when REDIS_URL is configured, otherwise None.

    Never raises — a missing or unreachable Redis is treated as a cache miss so
    the application degrades gracefully to always hitting the database.
    """
    if not settings.REDIS_URL:
        return None
    try:
        import redis as redis_lib
        return redis_lib.from_url(settings.REDIS_URL, decode_responses=True, socket_connect_timeout=1)
    except Exception:  # pragma: no cover
        logger.warning("redis_unavailable url=%s", settings.REDIS_URL)
        return None


def _cache_get(subscription_id: str) -> dict | None:
    client = _get_redis_client()
    if client is None:
        return None
    try:
        raw = client.get(f"{_CACHE_KEY_PREFIX}{subscription_id}")
        return json.loads(raw) if raw else None
    except Exception:  # pragma: no cover
        return None


def _cache_set(subscription_id: str, data: dict) -> None:
    client = _get_redis_client()
    if client is None:
        return
    try:
        client.setex(
            f"{_CACHE_KEY_PREFIX}{subscription_id}",
            settings.SUBSCRIPTION_CACHE_TTL_SECONDS,
            json.dumps(data),
        )
    except Exception:  # pragma: no cover
        pass


def _cache_invalidate(subscription_id: str) -> None:
    client = _get_redis_client()
    if client is None:
        return
    try:
        client.delete(f"{_CACHE_KEY_PREFIX}{subscription_id}")
    except Exception:  # pragma: no cover
        pass


@lru_cache(maxsize=8)
def _get_session_factory(database_url: str):
    """Compatibility helper used by tests and billing DB access paths.

    Uses shared engine/session helpers from db_session and guarantees schema
    existence for the specific target URL before returning the factory.
    """
    engine = get_engine(database_url)
    Base.metadata.create_all(bind=engine)
    return get_session_factory(database_url)


def upsert_subscription_record(
    subscription_id: str,
    customer_id: str | None,
    status: str,
    plan: str | None,
    tenant_id: str | None = None,
) -> dict:
    if not settings.DATABASE_URL:
        return {"persisted": False, "reason": "database_not_configured"}

    session_factory = _get_session_factory(settings.DATABASE_URL)

    try:
        with session_factory() as session:
            subscription = (
                session.query(Subscription)
                .filter_by(external_subscription_id=subscription_id)
                .one_or_none()
            )

            if subscription is None:
                subscription = Subscription(
                    tenant_id=tenant_id,
                    external_subscription_id=subscription_id,
                    start_date=datetime.now(timezone.utc),
                )
                session.add(subscription)

            subscription.external_customer_id = customer_id
            subscription.status = status
            subscription.plan = plan
            if tenant_id:
                subscription.tenant_id = tenant_id

            if status in {"canceled", "incomplete_expired", "unpaid"}:
                subscription.end_date = datetime.now(timezone.utc)
            else:
                subscription.end_date = None

            session.commit()

            result = {
                "persisted": True,
                "subscription_id": subscription.external_subscription_id,
                "status": subscription.status,
            }
            _cache_invalidate(subscription_id)
            return result
    except Exception as exc:  # pragma: no cover - defensive safety for webhook path
        logger.exception("subscription_persist_failed subscription_id=%s", subscription_id)
        return {"persisted": False, "reason": str(exc)}


def record_webhook_event(event_id: str, event_type: str | None = None) -> bool:
    """Return True when the event is first seen, False when it is a duplicate."""
    if not settings.DATABASE_URL:
        return True

    session_factory = _get_session_factory(settings.DATABASE_URL)

    try:
        with session_factory() as session:
            existing = session.query(StripeWebhookEvent).filter_by(event_id=event_id).one_or_none()
            if existing is not None:
                return False

            session.add(StripeWebhookEvent(event_id=event_id, event_type=event_type))
            session.commit()
            return True
    except IntegrityError:
        return False


def get_subscription_record(subscription_id: str) -> dict | None:
    """Return subscription data dict or None if not found.

    Results are cached in Redis (when configured) for
    ``SUBSCRIPTION_CACHE_TTL_SECONDS`` seconds to reduce DB load.
    """
    cached = _cache_get(subscription_id)
    if cached is not None:
        logger.debug("subscription_cache_hit subscription_id=%s", subscription_id)
        return cached

    if not settings.DATABASE_URL:
        return None

    session_factory = _get_session_factory(settings.DATABASE_URL)
    with session_factory() as session:
        row = (
            session.query(Subscription)
            .filter_by(external_subscription_id=subscription_id)
            .one_or_none()
        )
        if row is None:
            return None
        record = {
            "subscription_id": row.external_subscription_id,
            "customer_id": row.external_customer_id,
            "status": row.status,
            "plan": row.plan,
            "tenant_id": row.tenant_id,
            "start_date": row.start_date.isoformat() if row.start_date else None,
            "end_date": row.end_date.isoformat() if row.end_date else None,
        }
        _cache_set(subscription_id, record)
        return record