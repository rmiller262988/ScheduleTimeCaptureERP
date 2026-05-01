"""Tests for AI service layer, feature store models, Celery tasks, and AI API routes.

All tests use the in-process SQLite database created by FastAPI's TestClient so
no external Postgres or Redis connection is required.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

import feature_store_models  # noqa: F401 – must be imported before TestClient triggers create_all
import main
from ai_service import AIServiceLayer
from db_session import ensure_schema_ready, get_session_factory
from feature_store_models import EmployeeFeatureVector, InferenceLog, ModelRegistryEntry


@pytest.fixture(autouse=True, scope="session")
def _schema():
    """Ensure all tables exist once per test session."""
    ensure_schema_ready()

client = TestClient(main.app)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _auth_headers(role: str = "manager") -> dict[str, str]:
    username = f"user_{uuid4().hex[:8]}"
    password = "StrongPass123"
    r = client.post(
        "/api/v1/auth/register",
        json={"username": username, "password": password, "role": role},
    )
    assert r.status_code == 201
    t = client.post("/api/v1/auth/token", data={"username": username, "password": password})
    assert t.status_code == 200
    return {"Authorization": f"Bearer {t.json()['access_token']}"}


def _seed_feature_vector(employee_id: str, tenant_id: str = "t1") -> None:
    db = get_session_factory()()
    existing = (
        db.query(EmployeeFeatureVector)
        .filter_by(employee_id=employee_id, feature_window="30d")
        .one_or_none()
    )
    if existing is None:
        db.add(
            EmployeeFeatureVector(
                employee_id=employee_id,
                tenant_id=tenant_id,
                feature_window="30d",
                avg_hours_per_shift=7.5,
                overtime_rate=0.1,
                approval_rate=0.95,
                clock_in_punctuality_score=0.98,
                shift_completion_rate=1.0,
                absence_count=0,
                avg_shift_length_hours=7.5,
            )
        )
        db.commit()
    db.close()


def _seed_model_registry(model_name: str, version: str = "1.0.0") -> None:
    db = get_session_factory()()
    existing = (
        db.query(ModelRegistryEntry)
        .filter_by(model_name=model_name, version=version)
        .one_or_none()
    )
    if existing is None:
        db.add(
            ModelRegistryEntry(
                model_name=model_name,
                version=version,
                artifact_path="models/test.pt",
                input_features='["avg_hours_per_shift"]',
                output_type="regression",
                is_active=True,
            )
        )
        db.commit()
    db.close()


# ---------------------------------------------------------------------------
# Unit tests: AIServiceLayer
# ---------------------------------------------------------------------------

class TestAIServiceLayer:
    def test_register_and_predict(self) -> None:
        svc = AIServiceLayer()
        svc.register_predictor("double", lambda f: f[0] * 2)
        result = svc.predict("double", [3.0])
        assert result["model"] == "double"
        assert result["prediction"] == pytest.approx(6.0)

    def test_predict_unknown_model_raises(self) -> None:
        svc = AIServiceLayer()
        with pytest.raises(KeyError, match="Unknown model"):
            svc.predict("ghost_model", [1.0])

    def test_predict_with_logging_no_db(self) -> None:
        svc = AIServiceLayer()
        svc.register_predictor("const", lambda _f: 42.0)
        result = svc.predict_with_logging("const", [1.0, 2.0])
        assert result["prediction"] == pytest.approx(42.0)
        assert "latency_ms" in result

    def test_predict_with_logging_writes_inference_log(self) -> None:
        svc = AIServiceLayer()
        svc.register_predictor("log_test", lambda _f: 7.7)
        db = get_session_factory()()
        try:
            svc.predict_with_logging(
                "log_test", [1.0, 2.0], employee_id="emp-log-1", tenant_id="t1", db=db
            )
            db.commit()
            rows = db.query(InferenceLog).filter_by(employee_id="emp-log-1").all()
            assert len(rows) >= 1
            assert rows[-1].prediction == pytest.approx(7.7)
        finally:
            db.close()

    def test_get_features_from_store_missing_returns_none(self) -> None:
        svc = AIServiceLayer()
        db = get_session_factory()()
        try:
            result = svc.get_features_from_store("emp-missing-xyz", db=db)
            assert result is None
        finally:
            db.close()

    def test_get_features_from_store_hit(self) -> None:
        employee_id = f"emp-feat-{uuid4().hex[:6]}"
        _seed_feature_vector(employee_id)
        svc = AIServiceLayer()
        db = get_session_factory()()
        try:
            vec = svc.get_features_from_store(employee_id, db=db)
            assert vec is not None
            assert len(vec) == 7
            assert all(isinstance(v, float) for v in vec)
        finally:
            db.close()

    def test_predict_from_store_returns_none_when_no_features(self) -> None:
        svc = AIServiceLayer()
        svc.register_predictor("no_feat_model", lambda _f: 0.0)
        db = get_session_factory()()
        try:
            result = svc.predict_from_store("no_feat_model", "ghost-employee-99", db=db)
            assert result is None
        finally:
            db.close()

    def test_predict_from_store_returns_result_when_features_exist(self) -> None:
        employee_id = f"emp-ps-{uuid4().hex[:6]}"
        _seed_feature_vector(employee_id)
        svc = AIServiceLayer()
        svc.register_predictor("store_model", lambda f: sum(f))
        db = get_session_factory()()
        try:
            result = svc.predict_from_store("store_model", employee_id, db=db)
            assert result is not None
            assert "prediction" in result
        finally:
            db.close()

    def test_register_pytorch_model_raises_without_torch(self) -> None:
        svc = AIServiceLayer()
        with patch("ai_models.is_torch_available", return_value=False):
            import ai_models
            from ai_models import TorchNotAvailableError
            with pytest.raises(TorchNotAvailableError):
                svc.register_pytorch_model("no_torch", MagicMock())


# ---------------------------------------------------------------------------
# Unit tests: feature store ORM models
# ---------------------------------------------------------------------------

class TestFeatureStoreModels:
    def test_employee_feature_vector_roundtrip(self) -> None:
        employee_id = f"emp-orm-{uuid4().hex[:6]}"
        db = get_session_factory()()
        try:
            db.add(
                EmployeeFeatureVector(
                    employee_id=employee_id,
                    tenant_id="t-orm",
                    feature_window="7d",
                    avg_hours_per_shift=8.0,
                    overtime_rate=0.2,
                    approval_rate=0.9,
                    clock_in_punctuality_score=0.95,
                    shift_completion_rate=1.0,
                    absence_count=1,
                    avg_shift_length_hours=8.0,
                )
            )
            db.commit()
            row = (
                db.query(EmployeeFeatureVector)
                .filter_by(employee_id=employee_id, feature_window="7d")
                .one()
            )
            assert row.approval_rate == pytest.approx(0.9)
            assert row.absence_count == 1
        finally:
            db.close()

    def test_model_registry_entry_roundtrip(self) -> None:
        db = get_session_factory()()
        try:
            model_name = f"mdl-{uuid4().hex[:6]}"
            db.add(
                ModelRegistryEntry(
                    model_name=model_name,
                    version="2.0.0",
                    artifact_path="models/test.pt",
                    output_type="binary_classification",
                    is_active=True,
                )
            )
            db.commit()
            row = db.query(ModelRegistryEntry).filter_by(model_name=model_name).one()
            assert row.version == "2.0.0"
            assert row.is_active is True
        finally:
            db.close()

    def test_inference_log_roundtrip(self) -> None:
        db = get_session_factory()()
        try:
            db.add(
                InferenceLog(
                    model_name="test_model",
                    employee_id="emp-il-1",
                    tenant_id="t-il",
                    input_features="[1.0, 2.0]",
                    prediction=3.5,
                    latency_ms=12.3,
                )
            )
            db.commit()
            row = db.query(InferenceLog).filter_by(employee_id="emp-il-1").first()
            assert row.prediction == pytest.approx(3.5)
            assert row.latency_ms == pytest.approx(12.3)
        finally:
            db.close()


# ---------------------------------------------------------------------------
# Unit tests: Celery tasks (no broker — call task function directly)
# ---------------------------------------------------------------------------

class TestAITasks:
    def test_compute_employee_features_no_entries_produces_zero_vector(self) -> None:
        from tasks_ai import compute_employee_features

        employee_id = f"emp-cel-{uuid4().hex[:6]}"
        result = compute_employee_features.run(employee_id=employee_id, tenant_id="t-cel", window_days=30)

        assert result["employee_id"] == employee_id
        assert result["features_computed"] == 7
        assert result["entry_count"] == 0

        db = get_session_factory()()
        try:
            row = (
                db.query(EmployeeFeatureVector)
                .filter_by(employee_id=employee_id, feature_window="30d")
                .one_or_none()
            )
            assert row is not None
            assert row.avg_hours_per_shift == pytest.approx(0.0)
        finally:
            db.close()

    def test_compute_employee_features_upsert(self) -> None:
        """Running the task twice should update, not duplicate."""
        from tasks_ai import compute_employee_features

        employee_id = f"emp-ups-{uuid4().hex[:6]}"
        compute_employee_features.run(employee_id=employee_id, window_days=30)
        compute_employee_features.run(employee_id=employee_id, window_days=30)

        db = get_session_factory()()
        try:
            count = (
                db.query(EmployeeFeatureVector)
                .filter_by(employee_id=employee_id, feature_window="30d")
                .count()
            )
            assert count == 1
        finally:
            db.close()

    def test_run_batch_inference_skips_employees_with_no_features(self) -> None:
        from tasks_ai import run_batch_inference

        result = run_batch_inference.run(
            model_name="stub_model",
            employee_ids=["ghost-1", "ghost-2"],
            tenant_id="t-bi",
        )
        assert result["skipped"] == 2
        assert result["processed"] == 0

    def test_run_batch_inference_processes_employees_with_features(self) -> None:
        from tasks_ai import run_batch_inference

        employee_id = f"emp-bi-{uuid4().hex[:6]}"
        _seed_feature_vector(employee_id)

        result = run_batch_inference.run(
            model_name="stub_model",
            employee_ids=[employee_id],
            tenant_id="t-bi",
        )
        assert result["processed"] == 1
        assert result["skipped"] == 0


# ---------------------------------------------------------------------------
# API route tests
# ---------------------------------------------------------------------------

class TestAIRoutes:
    def test_predict_returns_404_for_unknown_model(self) -> None:
        headers = _auth_headers()
        resp = client.post(
            "/api/v1/ai/predict/nonexistent_model_xyz",
            json={"features": [1.0, 2.0]},
            headers=headers,
        )
        assert resp.status_code == 404

    def test_predict_registered_model(self) -> None:
        # Register a stub predictor on the module-level service singleton.
        import ai_routes
        ai_routes.service.register_predictor("route_test_model", lambda f: 99.9)

        headers = _auth_headers()
        resp = client.post(
            "/api/v1/ai/predict/route_test_model",
            json={"features": [1.0, 2.0], "employee_id": "emp-route-1"},
            headers=headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["model"] == "route_test_model"
        assert data["prediction"] == pytest.approx(99.9)

    def test_get_features_returns_404_for_missing_employee(self) -> None:
        headers = _auth_headers()
        resp = client.get("/api/v1/ai/features/emp-no-such", headers=headers)
        assert resp.status_code == 404

    def test_get_features_returns_vector_for_seeded_employee(self) -> None:
        employee_id = f"emp-route-feat-{uuid4().hex[:6]}"
        _seed_feature_vector(employee_id)
        headers = _auth_headers()
        resp = client.get(f"/api/v1/ai/features/{employee_id}", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["employee_id"] == employee_id
        assert "avg_hours_per_shift" in data

    def test_compute_features_endpoint_enqueues_tasks(self) -> None:
        headers = _auth_headers()
        with patch("tasks_ai.compute_employee_features.delay") as mock_delay:
            mock_task = MagicMock()
            mock_task.id = "fake-task-id"
            mock_delay.return_value = mock_task
            resp = client.post(
                "/api/v1/ai/features/compute",
                json={"employee_ids": ["emp-a", "emp-b"], "window_days": 30},
                headers=headers,
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["enqueued"] == 2
        assert len(data["jobs"]) == 2

    def test_batch_predict_endpoint_enqueues_task(self) -> None:
        headers = _auth_headers()
        with patch("tasks_ai.run_batch_inference.delay") as mock_delay:
            mock_task = MagicMock()
            mock_task.id = "fake-batch-task"
            mock_delay.return_value = mock_task
            resp = client.post(
                "/api/v1/ai/batch-predict",
                json={"model_name": "stub_model", "employee_ids": ["emp-a"]},
                headers=headers,
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["task_id"] == "fake-batch-task"

    def test_list_models_returns_active_entries(self) -> None:
        _seed_model_registry("listed_model")
        headers = _auth_headers()
        resp = client.get("/api/v1/ai/models", headers=headers)
        assert resp.status_code == 200
        names = [m["model_name"] for m in resp.json()["models"]]
        assert "listed_model" in names

    def test_inference_log_returns_entries_for_known_employee(self) -> None:
        employee_id = f"emp-il-route-{uuid4().hex[:6]}"
        db = get_session_factory()()
        try:
            db.add(
                InferenceLog(
                    model_name="route_log_model",
                    employee_id=employee_id,
                    prediction=5.5,
                    latency_ms=8.0,
                )
            )
            db.commit()
        finally:
            db.close()

        headers = _auth_headers()
        resp = client.get(f"/api/v1/ai/inference-log/{employee_id}", headers=headers)
        assert resp.status_code == 200
        entries = resp.json()["entries"]
        assert len(entries) >= 1
        assert entries[0]["model_name"] == "route_log_model"

    def test_unauthenticated_predict_returns_401_or_403(self) -> None:
        resp = client.post(
            "/api/v1/ai/predict/some_model",
            json={"features": [1.0]},
        )
        assert resp.status_code in (401, 403)
