import httpx
import pytest

import db_session
import tasks_celery_exports
import webhook_delivery


def test_get_engine_defaults_to_sqlite_memory(monkeypatch) -> None:
    monkeypatch.setattr(db_session.settings, "DATABASE_URL", "")
    db_session.get_engine.cache_clear()
    engine = db_session.get_engine(None)
    assert "sqlite" in str(engine.url)


def test_get_db_yields_session_and_closes() -> None:
    db_session.get_engine.cache_clear()
    db_session.get_session_factory.cache_clear()
    generator = db_session.get_db()
    session = next(generator)
    assert session is not None
    try:
        next(generator)
    except StopIteration:
        pass


def test_deliver_webhook_success(monkeypatch) -> None:
    def fake_post(url, json, headers, timeout):
        return httpx.Response(200, text="ok")

    monkeypatch.setattr(webhook_delivery.httpx, "post", fake_post)
    result = webhook_delivery.deliver_webhook("https://example.com/hook", {"x": 1})
    assert result["delivered"] is True
    assert result["status_code"] == 200


def test_deliver_webhook_retries_server_error(monkeypatch) -> None:
    calls = {"n": 0}

    def fake_post(url, json, headers, timeout):
        calls["n"] += 1
        if calls["n"] < 3:
            return httpx.Response(500, text="retry")
        return httpx.Response(204, text="")

    monkeypatch.setattr(webhook_delivery.httpx, "post", fake_post)
    result = webhook_delivery.deliver_webhook("https://example.com/hook", {"x": 1}, max_retries=3)
    assert result["delivered"] is True
    assert result["attempt"] == 3


def test_deliver_webhook_signs_payload(monkeypatch) -> None:
    captured = {}

    def fake_post(url, json, headers, timeout):
        captured.update(headers)
        return httpx.Response(200, text="ok")

    monkeypatch.setattr(webhook_delivery.httpx, "post", fake_post)
    result = webhook_delivery.deliver_webhook(
        "https://example.com/hook",
        {"x": 1},
        signing_secret="secret",
    )
    assert result["delivered"] is True
    assert captured["x-signature"].startswith("sha256=")


def test_deliver_webhook_handles_http_exception(monkeypatch) -> None:
    def fake_post(url, json, headers, timeout):
        raise httpx.ConnectError("boom")

    monkeypatch.setattr(webhook_delivery.httpx, "post", fake_post)
    result = webhook_delivery.deliver_webhook("https://example.com/hook", {"x": 1}, max_retries=2)
    assert result["delivered"] is False
    assert result["attempt"] == 2


# ---------------------------------------------------------------------------
# redeliver_webhook Celery task
# ---------------------------------------------------------------------------

def test_redeliver_webhook_success(monkeypatch) -> None:
    def fake_deliver(url, payload, signing_secret):
        return {"delivered": True, "status_code": 200, "attempt": 1}

    monkeypatch.setattr(tasks_celery_exports, "deliver_webhook", fake_deliver)
    result = tasks_celery_exports.redeliver_webhook.run(
        "https://example.com/hook", {"event": "test"}
    )
    assert result["delivered"] is True


def test_redeliver_webhook_stamps_idempotency_key(monkeypatch) -> None:
    captured = {}

    def fake_deliver(url, payload, signing_secret):
        captured.update(payload)
        return {"delivered": True, "status_code": 200, "attempt": 1}

    monkeypatch.setattr(tasks_celery_exports, "deliver_webhook", fake_deliver)
    tasks_celery_exports.redeliver_webhook.run(
        "https://example.com/hook", {"event": "test"}, idempotency_key="idem_99"
    )
    assert captured["idempotency_key"] == "idem_99"


def test_redeliver_webhook_raises_on_failure(monkeypatch) -> None:
    from celery.exceptions import Retry

    def fake_deliver(url, payload, signing_secret):
        return {"delivered": False, "status_code": 500, "attempt": 1, "error": "server error"}

    monkeypatch.setattr(tasks_celery_exports, "deliver_webhook", fake_deliver)
    with pytest.raises((Retry, RuntimeError)):
        tasks_celery_exports.redeliver_webhook.run(
            "https://example.com/hook", {"event": "test"}
        )