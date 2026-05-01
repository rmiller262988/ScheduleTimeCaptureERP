from fastapi.testclient import TestClient
from jose import jwt

import main
import security
import tasks_celery_exports
import tasks_exports
from export_service import mark_export_status

client = TestClient(main.app)


def test_openapi_is_available() -> None:
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert response.json()["info"]["title"] == "Workforce System of Engagement"


def test_auth_token_endpoint_rejects_json_body_without_query_params() -> None:
    response = client.post("/api/v1/auth/token", json={"username": "u", "password": "p"})
    assert response.status_code == 422


def test_auth_token_endpoint_rejects_invalid_credentials() -> None:
    response = client.post(
        "/api/v1/auth/token",
        data={"username": "u", "password": "p"},
    )
    assert response.status_code == 401


def test_create_access_token_round_trip_decode(monkeypatch) -> None:
    monkeypatch.setattr(security.settings, "JWT_SECRET", "integration-secret")
    monkeypatch.setattr(security.settings, "JWT_ALGORITHM", "HS256")
    monkeypatch.setattr(security.settings, "ACCESS_TOKEN_EXPIRE_MINUTES", 5)

    token = security.create_access_token("employee-123")
    decoded = jwt.decode(token, "integration-secret", algorithms=["HS256"])
    assert decoded["sub"] == "employee-123"
    assert "exp" in decoded


def test_export_task_flow_and_status_marking(monkeypatch) -> None:
    records = [{"external_adp_id": "A-7", "hours": 8}]

    def fake_push(self, incoming):
        assert incoming == records
        return {"status": "submitted", "payload": {"timeCards": [{"associateOID": "A-7"}]}}

    monkeypatch.setattr(tasks_exports.ADPAdapter, "push_time_entries", fake_push)

    result = tasks_exports.export_time_entries("adp", records)
    assert result["status"] == "submitted"

    marked = mark_export_status(export_id=101, status="SENT", ref="EXT-101")
    assert marked == {"export_id": 101, "status": "SENT", "reference": "EXT-101"}


def test_replay_export_task_returns_replayed_status() -> None:
    result = tasks_celery_exports.replay_export.run(55)
    assert result == {"export_id": 55, "status": "REPLAYED"}