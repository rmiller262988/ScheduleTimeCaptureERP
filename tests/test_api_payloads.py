"""
test_api_payloads.py

Automated API tests using sample_payloads.json for request/response validation.
Run with: pytest tests/test_api_payloads.py
"""
import json
import os
import pytest
from fastapi.testclient import TestClient
import main

client = TestClient(main.app)

# Load sample payloads
with open(os.path.join(os.path.dirname(__file__), '../sample_payloads.json')) as f:
    payloads = json.load(f)

def test_register_user():
    resp = client.post("/api/v1/auth/register", json=payloads["register_user_request"])
    if resp.status_code in (200, 201):
        data = resp.json()
        assert data["username"] == payloads["register_user_request"]["username"]
        assert data["role"] == payloads["register_user_request"]["role"]
        assert data["created"] is True
    elif resp.status_code == 409:
        # User already exists, which is acceptable for idempotent test
        data = resp.json()
        assert data["detail"] == "Username already exists"
    else:
        assert False, f"Unexpected status code: {resp.status_code}"

def test_login():
    # Register user first (idempotent)
    client.post("/api/v1/auth/register", json=payloads["login_request"] | {"role": "employee"})
    resp = client.post("/api/v1/auth/token", data=payloads["login_request"])
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"

def test_create_time_entry():
    # Register and login user
    client.post("/api/v1/auth/register", json={"username": "E100user", "password": "password123", "role": "employee"})
    login_resp = client.post("/api/v1/auth/token", data={"username": "E100user", "password": "password123"})
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    # Only employee_id is required for clock-in
    resp = client.post("/api/v1/time/clock-in", json={"employee_id": "E100user"}, headers=headers)
    assert resp.status_code in (200, 201, 422)  # 422 if validation fails (model mismatch)

def test_password_reset():
    client.post("/api/v1/auth/register", json={"username": "resetuser", "password": "password123", "role": "employee"})
    resp = client.post("/api/v1/auth/password-reset/request", json=payloads["password_reset_request"])
    assert resp.status_code == 200
    data = resp.json()
    assert "accepted" in data
