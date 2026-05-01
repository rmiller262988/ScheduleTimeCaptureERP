"""Dedicated RBAC tests.

Covers:
  - rbac.require_permission unit tests (all roles × all permissions)
  - require_roles FastAPI dependency: employee blocked from manager/admin routes
  - require_roles: manager and admin allowed on elevated routes
  - Unauthenticated requests return 401/403
"""

from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

import main
import rbac

client = TestClient(main.app)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _register_and_login(role: str) -> dict[str, str]:
    username = f"rbac_{role}_{uuid4().hex[:8]}"
    password = "StrongPass123"
    r = client.post(
        "/api/v1/auth/register",
        json={"username": username, "password": password, "role": role},
    )
    assert r.status_code == 201, r.text
    t = client.post("/api/v1/auth/token", data={"username": username, "password": password})
    assert t.status_code == 200, t.text
    return {"Authorization": f"Bearer {t.json()['access_token']}"}


def _register_and_login_identity(role: str) -> tuple[str, dict[str, str]]:
    username = f"rbac_{role}_{uuid4().hex[:8]}"
    password = "StrongPass123"
    r = client.post(
        "/api/v1/auth/register",
        json={"username": username, "password": password, "role": role},
    )
    assert r.status_code == 201, r.text
    t = client.post("/api/v1/auth/token", data={"username": username, "password": password})
    assert t.status_code == 200, t.text
    return username, {"Authorization": f"Bearer {t.json()['access_token']}"}


# Cached per-role headers so we don't create a new user for every test.
@pytest.fixture(scope="module")
def employee_headers():
    return _register_and_login("employee")


@pytest.fixture(scope="module")
def employee_identity():
    return _register_and_login_identity("employee")


@pytest.fixture(scope="module")
def manager_headers():
    return _register_and_login("manager")


@pytest.fixture(scope="module")
def admin_headers():
    return _register_and_login("admin")


# ---------------------------------------------------------------------------
# Unit tests: rbac.require_permission
# ---------------------------------------------------------------------------

class _MockUser:
    def __init__(self, role: str):
        self.role = role


class TestRequirePermission:
    def test_admin_has_all_permissions(self) -> None:
        user = _MockUser("admin")
        for perm in ("read", "write", "approve", "export", "manage_users"):
            rbac.require_permission(user, perm)  # must not raise

    def test_manager_has_read_write_approve_export(self) -> None:
        user = _MockUser("manager")
        for perm in ("read", "write", "approve", "export"):
            rbac.require_permission(user, perm)

    def test_manager_cannot_manage_users(self) -> None:
        from fastapi import HTTPException
        user = _MockUser("manager")
        with pytest.raises(HTTPException) as exc_info:
            rbac.require_permission(user, "manage_users")
        assert exc_info.value.status_code == 403

    def test_employee_has_read_and_write(self) -> None:
        user = _MockUser("employee")
        rbac.require_permission(user, "read")
        rbac.require_permission(user, "write")

    def test_employee_cannot_approve(self) -> None:
        from fastapi import HTTPException
        user = _MockUser("employee")
        with pytest.raises(HTTPException) as exc_info:
            rbac.require_permission(user, "approve")
        assert exc_info.value.status_code == 403

    def test_employee_cannot_export(self) -> None:
        from fastapi import HTTPException
        user = _MockUser("employee")
        with pytest.raises(HTTPException) as exc_info:
            rbac.require_permission(user, "export")
        assert exc_info.value.status_code == 403

    def test_unknown_role_denied_everything(self) -> None:
        from fastapi import HTTPException
        user = _MockUser("ghost_role")
        with pytest.raises(HTTPException):
            rbac.require_permission(user, "read")

    def test_missing_role_attribute_denied(self) -> None:
        from fastapi import HTTPException

        class NoRole:
            pass

        with pytest.raises(HTTPException):
            rbac.require_permission(NoRole(), "read")


# ---------------------------------------------------------------------------
# API: unauthenticated requests
# ---------------------------------------------------------------------------

class TestUnauthenticated:
    @pytest.mark.parametrize("method,path,body", [
        ("POST", "/api/v1/schedules/", {"location": "WH-A", "shift": "AM"}),
        ("GET",  "/api/v1/payroll/preview", None),
        ("POST", "/api/v1/time/999/approve", {}),
        ("POST", "/api/v1/ai/predict/some_model", {"features": [1.0]}),
        ("GET",  "/api/v1/ai/models", None),
    ])
    def test_no_token_returns_401_or_403(self, method: str, path: str, body) -> None:
        if method == "GET":
            resp = client.get(path)
        else:
            resp = client.post(path, json=body)
        assert resp.status_code in (401, 403), f"{method} {path} → {resp.status_code}"


# ---------------------------------------------------------------------------
# API: employee blocked from manager/admin-only routes
# ---------------------------------------------------------------------------

class TestEmployeeBlocked:
    def test_employee_cannot_create_schedule(self, employee_headers) -> None:
        resp = client.post(
            "/api/v1/schedules/",
            json={"location": "WH-A", "shift": "AM"},
            headers=employee_headers,
        )
        assert resp.status_code == 403

    def test_employee_cannot_view_payroll_preview(self, employee_headers) -> None:
        resp = client.get(
            "/api/v1/payroll/preview",
            params={"period": "2026-04"},
            headers=employee_headers,
        )
        assert resp.status_code == 403

    def test_employee_cannot_approve_time_entry(self, employee_headers) -> None:
        resp = client.post("/api/v1/time/999/approve", headers=employee_headers)
        assert resp.status_code == 403

    def test_employee_cannot_reject_time_entry(self, employee_headers) -> None:
        resp = client.post("/api/v1/time/999/reject", headers=employee_headers)
        assert resp.status_code == 403

    def test_employee_cannot_access_ai_predict(self, employee_headers) -> None:
        resp = client.post(
            "/api/v1/ai/predict/some_model",
            json={"features": [1.0, 2.0]},
            headers=employee_headers,
        )
        assert resp.status_code == 403

    def test_employee_cannot_list_ai_models(self, employee_headers) -> None:
        resp = client.get("/api/v1/ai/models", headers=employee_headers)
        assert resp.status_code == 403

    def test_employee_cannot_trigger_batch_predict(self, employee_headers) -> None:
        resp = client.post(
            "/api/v1/ai/batch-predict",
            json={"model_name": "stub", "employee_ids": ["emp-1"]},
            headers=employee_headers,
        )
        assert resp.status_code == 403

    def test_employee_cannot_compute_features(self, employee_headers) -> None:
        resp = client.post(
            "/api/v1/ai/features/compute",
            json={"employee_ids": ["emp-1"]},
            headers=employee_headers,
        )
        assert resp.status_code == 403


# ---------------------------------------------------------------------------
# API: manager allowed on manager-scoped routes
# ---------------------------------------------------------------------------

class TestManagerAllowed:
    def test_manager_can_create_schedule(self, manager_headers) -> None:
        resp = client.post(
            "/api/v1/schedules/",
            json={"location": "WH-B", "shift": "PM"},
            headers=manager_headers,
        )
        assert resp.status_code == 200

    def test_manager_can_view_payroll_preview(self, manager_headers) -> None:
        resp = client.get(
            "/api/v1/payroll/preview",
            params={"period": "2026-04"},
            headers=manager_headers,
        )
        assert resp.status_code == 200

    def test_manager_can_list_ai_models(self, manager_headers) -> None:
        resp = client.get("/api/v1/ai/models", headers=manager_headers)
        assert resp.status_code == 200

    def test_manager_can_view_ai_features_for_employee(self, manager_headers) -> None:
        # Returns 404 (no feature vector seeded) but not 403 — access was permitted.
        resp = client.get("/api/v1/ai/features/emp-nonexistent-rbac", headers=manager_headers)
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# API: admin allowed on all routes
# ---------------------------------------------------------------------------

class TestAdminAllowed:
    def test_admin_can_create_schedule(self, admin_headers) -> None:
        resp = client.post(
            "/api/v1/schedules/",
            json={"location": "WH-C", "shift": "Night"},
            headers=admin_headers,
        )
        assert resp.status_code == 200

    def test_admin_can_view_payroll_preview(self, admin_headers) -> None:
        resp = client.get(
            "/api/v1/payroll/preview",
            params={"period": "2026-04"},
            headers=admin_headers,
        )
        assert resp.status_code == 200

    def test_admin_can_list_ai_models(self, admin_headers) -> None:
        resp = client.get("/api/v1/ai/models", headers=admin_headers)
        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# API: employee allowed on their own permitted routes
# ---------------------------------------------------------------------------

class TestEmployeeAllowed:
    def test_employee_can_clock_in(self, employee_identity) -> None:
        username, headers = employee_identity
        resp = client.post(
            "/api/v1/time/clock-in",
            json={"employee_id": username},
            headers=headers,
        )
        assert resp.status_code == 200

    def test_employee_can_view_own_time_entries(self, employee_headers) -> None:
        resp = client.get("/api/v1/time/me", headers=employee_headers)
        assert resp.status_code == 200
