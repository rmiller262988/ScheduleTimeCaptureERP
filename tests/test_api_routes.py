from uuid import uuid4

from fastapi.testclient import TestClient

import main
from audit_eventmodel import AuditEvent
from db_session import get_session_factory

client = TestClient(main.app)


def _auth_headers(role: str = "employee") -> dict[str, str]:
    username = f"user_{uuid4().hex[:8]}"
    password = "StrongPass123"
    register_response = client.post(
        "/api/v1/auth/register",
        json={"username": username, "password": password, "role": role},
    )
    assert register_response.status_code == 201
    token_response = client.post(
        "/api/v1/auth/token",
        data={"username": username, "password": password},
    )
    assert token_response.status_code == 200
    access_token = token_response.json()["access_token"]
    return {"Authorization": f"Bearer {access_token}"}


def test_payroll_preview_route() -> None:
    response = client.get(
        "/api/v1/payroll/preview",
        params={"period": "2026-04"},
        headers=_auth_headers(role="manager"),
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["period"] == "2026-04"
    assert "employees" in payload


def test_schedule_create_route() -> None:
    response = client.post(
        "/api/v1/schedules/",
        json={"location": "WH-A", "shift": "AM"},
        headers=_auth_headers(role="manager"),
    )
    assert response.status_code == 200
    assert response.json()["created"] is True
    assert response.json()["schedule"]["id"] > 0


def test_time_clock_in_and_out_routes() -> None:
    username = f"user_{uuid4().hex[:8]}"
    password = "StrongPass123"
    register_response = client.post(
        "/api/v1/auth/register",
        json={"username": username, "password": password, "role": "employee"},
    )
    assert register_response.status_code == 201

    token_response = client.post(
        "/api/v1/auth/token",
        data={"username": username, "password": password},
    )
    assert token_response.status_code == 200
    access_token = token_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {access_token}"}

    clock_in = client.post(
        "/api/v1/time/clock-in",
        json={"employee_id": username},
        headers=headers,
    )
    assert clock_in.status_code == 200
    assert clock_in.json()["status"] == "clocked-in"

    clock_out = client.post(
        "/api/v1/time/clock-out",
        json={"employee_id": username},
        headers=headers,
    )
    assert clock_out.status_code == 200
    assert clock_out.json()["status"] == "clocked-out"


def test_auth_token_route_uses_form_data() -> None:
    username = f"user_{uuid4().hex[:8]}"
    password = "StrongPass123"
    register_response = client.post(
        "/api/v1/auth/register",
        json={"username": username, "password": password, "role": "employee"},
    )
    assert register_response.status_code == 201
    response = client.post(
        "/api/v1/auth/token",
        data={"username": username, "password": password},
    )
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"


def test_auth_me_requires_and_accepts_bearer_token() -> None:
    username = f"user_{uuid4().hex[:8]}"
    password = "StrongPass123"
    register_response = client.post(
        "/api/v1/auth/register",
        json={"username": username, "password": password, "role": "employee"},
    )
    assert register_response.status_code == 201

    token_response = client.post(
        "/api/v1/auth/token",
        data={"username": username, "password": password},
    )
    access_token = token_response.json()["access_token"]

    me_response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert me_response.status_code == 200
    assert me_response.json()["username"] == username


def test_protected_routes_require_bearer_token() -> None:
    response = client.post("/api/v1/schedules/", json={"location": "WH-A", "shift": "AM"})
    assert response.status_code == 401


def test_employee_cannot_create_schedule() -> None:
    response = client.post(
        "/api/v1/schedules/",
        json={"location": "WH-A", "shift": "AM"},
        headers=_auth_headers(role="employee"),
    )
    assert response.status_code == 403


def test_password_reset_request_and_confirm_flow() -> None:
    username = f"user_{uuid4().hex[:8]}"
    old_password = "StrongPass123"
    new_password = "EvenStronger456"

    register_response = client.post(
        "/api/v1/auth/register",
        json={"username": username, "password": old_password, "role": "employee"},
    )
    assert register_response.status_code == 201

    reset_request = client.post("/api/v1/auth/password-reset/request", json={"username": username})
    assert reset_request.status_code == 200
    reset_token = reset_request.json()["reset_token"]
    assert reset_token is not None

    confirm_response = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={"username": username, "token": reset_token, "new_password": new_password},
    )
    assert confirm_response.status_code == 200
    assert confirm_response.json()["reset"] is True

    old_login = client.post(
        "/api/v1/auth/token",
        data={"username": username, "password": old_password},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/v1/auth/token",
        data={"username": username, "password": new_password},
    )
    assert new_login.status_code == 200


def test_healthz_and_observability_headers() -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert "X-Request-Id" in response.headers
    assert "X-Process-Time-Ms" in response.headers


def test_audit_events_are_recorded_for_mutations() -> None:
    username = f"user_{uuid4().hex[:8]}"
    password = "StrongPass123"

    session_factory = get_session_factory()
    with session_factory() as db:
        before_count = db.query(AuditEvent).count()

    register_response = client.post(
        "/api/v1/auth/register",
        json={"username": username, "password": password, "role": "manager"},
    )
    assert register_response.status_code == 201

    token_response = client.post(
        "/api/v1/auth/token",
        data={"username": username, "password": password},
    )
    assert token_response.status_code == 200
    access_token = token_response.json()["access_token"]
    headers = {"Authorization": f"Bearer {access_token}"}

    schedule_response = client.post(
        "/api/v1/schedules/",
        json={"location": "WH-B", "shift": "PM"},
        headers=headers,
    )
    assert schedule_response.status_code == 200

    clock_in = client.post(
        "/api/v1/time/clock-in",
        json={"employee_id": username},
        headers=headers,
    )
    assert clock_in.status_code == 200
    entry_id = clock_in.json()["entry_id"]

    clock_out = client.post(
        "/api/v1/time/clock-out",
        json={"employee_id": username},
        headers=headers,
    )
    assert clock_out.status_code == 200

    approve_response = client.post(f"/api/v1/time/{entry_id}/approve", headers=headers)
    assert approve_response.status_code == 200

    with session_factory() as db:
        after_count = db.query(AuditEvent).count()
        actions = {
            row.action
            for row in db.query(AuditEvent)
            .order_by(AuditEvent.id.desc())
            .limit(20)
            .all()
        }

    assert after_count >= before_count + 5
    assert "auth.register" in actions
    assert "auth.login" in actions
    assert "schedule.create" in actions
    assert "time_entry.clock_in" in actions
    assert "time_entry.clock_out" in actions
    assert "time_entry.approve" in actions