from fastapi.testclient import TestClient

import main
import payments

client = TestClient(main.app)

def test_checkout_session_requires_configuration(monkeypatch) -> None:
    monkeypatch.setattr(payments.settings, "STRIPE_SECRET_KEY", "")
    response = client.post("/api/v1/payments/checkout-session", json={"price_id": "price_123"})
    assert response.status_code == 500
    assert response.json()["detail"] == "Stripe is not configured"


def test_checkout_session_success(monkeypatch) -> None:
    monkeypatch.setattr(payments.settings, "STRIPE_SECRET_KEY", "sk_test_123")
    monkeypatch.setattr(payments.settings, "STRIPE_PRICE_ID", "price_default")
    monkeypatch.setattr(payments.settings, "APP_BASE_URL", "https://app.example.com")

    def fake_create(**kwargs):
        assert kwargs["line_items"][0]["price"] == "price_default"
        return {"id": "cs_test_123", "url": "https://checkout.stripe.com/pay/cs_test_123"}

    monkeypatch.setattr(payments.stripe.checkout.Session, "create", fake_create)
    response = client.post("/api/v1/payments/checkout-session", json={"quantity": 2})

    assert response.status_code == 200
    assert response.json()["session_id"] == "cs_test_123"
    assert response.json()["url"].startswith("https://checkout.stripe.com")


def test_webhook_accepts_unconfigured_secret(monkeypatch) -> None:
    monkeypatch.setattr(payments.settings, "STRIPE_WEBHOOK_SECRET", "")
    response = client.post("/api/v1/payments/webhook", content=b"{}")
    assert response.status_code == 200
    assert response.json()["received"] is True


def test_webhook_verifies_signature(monkeypatch) -> None:
    monkeypatch.setattr(payments.settings, "STRIPE_WEBHOOK_SECRET", "whsec_123")

    def fake_construct_event(payload, sig_header, secret):
        assert sig_header == "t=1,v1=sig"
        assert secret == "whsec_123"
        return {
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "subscription": "sub_123",
                    "customer": "cus_123",
                    "status": "active",
                    "client_reference_id": "tenant-1",
                }
            },
        }

    monkeypatch.setattr(payments.stripe.Webhook, "construct_event", fake_construct_event)
    captured = {}

    def fake_upsert(**kwargs):
        captured.update(kwargs)
        return {"persisted": True, "subscription_id": kwargs["subscription_id"], "status": kwargs["status"]}

    monkeypatch.setattr(payments, "upsert_subscription_record", fake_upsert)
    response = client.post(
        "/api/v1/payments/webhook",
        content=b"{}",
        headers={"stripe-signature": "t=1,v1=sig"},
    )

    assert response.status_code == 200
    assert response.json()["received"] is True
    assert response.json()["type"] == "checkout.session.completed"
    assert response.json()["persistence"]["persisted"] is True
    assert captured["subscription_id"] == "sub_123"
    assert captured["customer_id"] == "cus_123"


def test_webhook_duplicate_event_short_circuits(monkeypatch) -> None:
    monkeypatch.setattr(payments.settings, "STRIPE_WEBHOOK_SECRET", "whsec_123")

    def fake_construct_event(payload, sig_header, secret):
        return {
            "id": "evt_123",
            "type": "checkout.session.completed",
            "data": {"object": {"subscription": "sub_123"}},
        }

    monkeypatch.setattr(payments.stripe.Webhook, "construct_event", fake_construct_event)
    monkeypatch.setattr(payments, "record_webhook_event", lambda event_id, event_type=None: False)

    response = client.post(
        "/api/v1/payments/webhook",
        content=b"{}",
        headers={"stripe-signature": "t=1,v1=sig"},
    )

    assert response.status_code == 200
    assert response.json()["duplicate"] is True
    assert response.json()["event_id"] == "evt_123"


def test_get_subscription_not_found(monkeypatch) -> None:
    monkeypatch.setattr(payments, "get_subscription_record", lambda sub_id: None)
    response = client.get("/api/v1/payments/subscription/sub_missing")
    assert response.status_code == 404
    assert response.json()["detail"] == "Subscription not found"


def test_get_subscription_returns_record(monkeypatch) -> None:
    fake_record = {
        "subscription_id": "sub_abc",
        "customer_id": "cus_abc",
        "status": "active",
        "plan": "price_monthly",
        "tenant_id": "tenant_z",
        "start_date": "2026-01-01T00:00:00",
        "end_date": None,
    }
    monkeypatch.setattr(payments, "get_subscription_record", lambda sub_id: fake_record)
    response = client.get("/api/v1/payments/subscription/sub_abc")
    assert response.status_code == 200
    body = response.json()
    assert body["subscription_id"] == "sub_abc"
    assert body["status"] == "active"
    assert body["customer_id"] == "cus_abc"