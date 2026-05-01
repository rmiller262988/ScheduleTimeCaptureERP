from billing_service import (
    _cache_get,
    _cache_invalidate,
    _cache_set,
    _get_session_factory,
    get_subscription_record,
    record_webhook_event,
    upsert_subscription_record,
)
from db_models import StripeWebhookEvent, Subscription


def test_upsert_subscription_record_handles_missing_database(monkeypatch) -> None:
    monkeypatch.setattr("billing_service.settings.DATABASE_URL", "")
    result = upsert_subscription_record(
        subscription_id="sub_missing",
        customer_id="cus_missing",
        status="active",
        plan="pro",
    )
    assert result["persisted"] is False
    assert result["reason"] == "database_not_configured"


def test_upsert_subscription_record_create_and_update(monkeypatch, tmp_path) -> None:
    db_path = tmp_path / "billing_test.db"
    db_url = f"sqlite+pysqlite:///{db_path}"
    monkeypatch.setattr("billing_service.settings.DATABASE_URL", db_url)
    _get_session_factory.cache_clear()

    created = upsert_subscription_record(
        subscription_id="sub_001",
        customer_id="cus_001",
        status="active",
        plan="price_monthly",
        tenant_id="tenant_a",
    )
    assert created["persisted"] is True

    updated = upsert_subscription_record(
        subscription_id="sub_001",
        customer_id="cus_001",
        status="canceled",
        plan="price_monthly",
        tenant_id="tenant_a",
    )
    assert updated["persisted"] is True
    assert updated["status"] == "canceled"

    session_factory = _get_session_factory(db_url)
    with session_factory() as session:
        row = session.query(Subscription).filter_by(external_subscription_id="sub_001").one()
        assert row.external_customer_id == "cus_001"
        assert row.status == "canceled"
        assert row.end_date is not None


def test_record_webhook_event_is_idempotent(monkeypatch, tmp_path) -> None:
    db_path = tmp_path / "webhook_test.db"
    db_url = f"sqlite+pysqlite:///{db_path}"
    monkeypatch.setattr("billing_service.settings.DATABASE_URL", db_url)
    _get_session_factory.cache_clear()

    assert record_webhook_event("evt_001", "checkout.session.completed") is True
    assert record_webhook_event("evt_001", "checkout.session.completed") is False

    session_factory = _get_session_factory(db_url)
    with session_factory() as session:
        rows = session.query(StripeWebhookEvent).filter_by(event_id="evt_001").all()
        assert len(rows) == 1


def test_get_subscription_record_not_found(monkeypatch) -> None:
    monkeypatch.setattr("billing_service.settings.DATABASE_URL", "")
    assert get_subscription_record("sub_missing") is None


def test_get_subscription_record_returns_data(monkeypatch, tmp_path) -> None:
    db_path = tmp_path / "get_sub_test.db"
    db_url = f"sqlite+pysqlite:///{db_path}"
    monkeypatch.setattr("billing_service.settings.DATABASE_URL", db_url)
    _get_session_factory.cache_clear()

    upsert_subscription_record(
        subscription_id="sub_get",
        customer_id="cus_get",
        status="active",
        plan="price_annual",
        tenant_id="tenant_b",
    )

    record = get_subscription_record("sub_get")
    assert record is not None
    assert record["subscription_id"] == "sub_get"
    assert record["customer_id"] == "cus_get"
    assert record["status"] == "active"
    assert record["plan"] == "price_annual"
    assert record["tenant_id"] == "tenant_b"
    assert record["end_date"] is None


def test_get_subscription_record_unknown_id(monkeypatch, tmp_path) -> None:
    db_path = tmp_path / "no_sub_test.db"
    db_url = f"sqlite+pysqlite:///{db_path}"
    monkeypatch.setattr("billing_service.settings.DATABASE_URL", db_url)
    _get_session_factory.cache_clear()

    result = get_subscription_record("sub_unknown_xyz")
    assert result is None


# ---------------------------------------------------------------------------
# Redis cache layer
# ---------------------------------------------------------------------------

def _make_fake_redis():
    """Return a fakeredis client wired to an isolated in-memory server."""
    import fakeredis
    return fakeredis.FakeRedis(decode_responses=True)


def test_cache_set_and_get(monkeypatch) -> None:
    fake = _make_fake_redis()
    monkeypatch.setattr("billing_service._get_redis_client", lambda: fake)

    record = {"subscription_id": "sub_c1", "status": "active"}
    _cache_set("sub_c1", record)
    assert _cache_get("sub_c1") == record


def test_cache_miss_returns_none(monkeypatch) -> None:
    fake = _make_fake_redis()
    monkeypatch.setattr("billing_service._get_redis_client", lambda: fake)

    assert _cache_get("sub_never_set") is None


def test_cache_invalidate_removes_key(monkeypatch) -> None:
    fake = _make_fake_redis()
    monkeypatch.setattr("billing_service._get_redis_client", lambda: fake)

    _cache_set("sub_inv", {"status": "active"})
    _cache_invalidate("sub_inv")
    assert _cache_get("sub_inv") is None


def test_get_subscription_record_uses_cache(monkeypatch, tmp_path) -> None:
    """Second call should return cached value without hitting DB."""
    fake = _make_fake_redis()
    monkeypatch.setattr("billing_service._get_redis_client", lambda: fake)

    db_path = tmp_path / "cache_hit_test.db"
    db_url = f"sqlite+pysqlite:///{db_path}"
    monkeypatch.setattr("billing_service.settings.DATABASE_URL", db_url)
    _get_session_factory.cache_clear()

    upsert_subscription_record(
        subscription_id="sub_cached",
        customer_id="cus_cached",
        status="active",
        plan="price_monthly",
    )

    # First fetch — should populate cache
    first = get_subscription_record("sub_cached")
    assert first is not None
    assert first["status"] == "active"

    # Now disable DB access; second fetch must come from cache
    monkeypatch.setattr("billing_service.settings.DATABASE_URL", "")
    second = get_subscription_record("sub_cached")
    assert second == first


def test_upsert_invalidates_cache(monkeypatch, tmp_path) -> None:
    """Upsert should evict the cached entry so the next read is fresh."""
    fake = _make_fake_redis()
    monkeypatch.setattr("billing_service._get_redis_client", lambda: fake)

    db_path = tmp_path / "invalidate_test.db"
    db_url = f"sqlite+pysqlite:///{db_path}"
    monkeypatch.setattr("billing_service.settings.DATABASE_URL", db_url)
    _get_session_factory.cache_clear()

    upsert_subscription_record(
        subscription_id="sub_inv2",
        customer_id="cus_inv2",
        status="active",
        plan="price_a",
    )
    get_subscription_record("sub_inv2")  # populate cache

    # Update status — should invalidate cache
    upsert_subscription_record(
        subscription_id="sub_inv2",
        customer_id="cus_inv2",
        status="canceled",
        plan="price_a",
    )

    # Cache should be empty; fresh read from DB
    assert _cache_get("sub_inv2") is None
    fresh = get_subscription_record("sub_inv2")
    assert fresh is not None
    assert fresh["status"] == "canceled"


def test_cache_graceful_fallback_when_redis_unavailable(monkeypatch, tmp_path) -> None:
    """When Redis is unavailable, reads and writes fall back to DB silently."""
    monkeypatch.setattr("billing_service._get_redis_client", lambda: None)

    db_path = tmp_path / "no_redis_test.db"
    db_url = f"sqlite+pysqlite:///{db_path}"
    monkeypatch.setattr("billing_service.settings.DATABASE_URL", db_url)
    _get_session_factory.cache_clear()

    upsert_subscription_record(
        subscription_id="sub_nr",
        customer_id="cus_nr",
        status="active",
        plan="price_b",
    )
    result = get_subscription_record("sub_nr")
    assert result is not None
    assert result["status"] == "active"