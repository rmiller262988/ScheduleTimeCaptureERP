from fastapi.testclient import TestClient
import main

client = TestClient(main.app)

def test_marketplace_landing_missing_token():
    resp = client.get("/api/v1/marketplace/landing")
    assert resp.status_code == 422  # Missing required token param

def test_marketplace_landing_invalid_token(monkeypatch):
    # Patch httpx.post to simulate Azure returning 400
    import marketplace_azure
    def fake_post(*args, **kwargs):
        class FakeResp:
            status_code = 400
            text = "Invalid token"
            def json(self): return {}
        return FakeResp()
    monkeypatch.setattr(marketplace_azure.httpx, "post", fake_post)
    resp = client.get("/api/v1/marketplace/landing?token=badtoken")
    assert resp.status_code == 502
    assert resp.json()["detail"] == "Failed to resolve marketplace token"

def test_marketplace_activate_invalid(monkeypatch):
    import marketplace_azure
    def fake_post(*args, **kwargs):
        class FakeResp:
            status_code = 400
            text = "Activation failed"
            def json(self): return {}
        return FakeResp()
    monkeypatch.setattr(marketplace_azure.httpx, "post", fake_post)
    resp = client.post(
        "/api/v1/marketplace/subscriptions/subid123/activate",
        json={"plan_id": "planA", "quantity": 1}
    )
    assert resp.status_code == 502
    assert resp.json()["detail"] == "Failed to activate marketplace subscription"
