"""AI service layer for model registration, inference orchestration, and feature store integration."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from importlib import import_module
from typing import Any

logger = logging.getLogger(__name__)

Predictor = Callable[[list[float]], float]

# Canonical ordered feature list used when converting EmployeeFeatureVector to a float list.
FEATURE_VECTOR_ORDER = [
    "avg_hours_per_shift",
    "overtime_rate",
    "approval_rate",
    "clock_in_punctuality_score",
    "shift_completion_rate",
    "absence_count",
    "avg_shift_length_hours",
]


class AIServiceLayer:
    def __init__(self) -> None:
        self._models: dict[str, Predictor] = {}

    @staticmethod
    def _ai_models():
        return import_module("ai_models")

    def register_predictor(self, model_name: str, predictor: Predictor) -> None:
        self._models[model_name] = predictor

    def register_pytorch_model(self, model_name: str, model) -> None:
        """Register a torch model for simple single-row inference."""
        ai_models = self._ai_models()
        if not ai_models.is_torch_available():
            raise ai_models.TorchNotAvailableError(
                "PyTorch is not installed. Install optional AI deps: `pip install -r requirements-ai.txt`."
            )

        torch, _nn = ai_models.require_torch()

        def predictor(features: list[float]) -> float:
            model.eval()
            tensor = torch.tensor([features], dtype=torch.float32)
            with torch.no_grad():
                output = model(tensor).squeeze().item()
            return float(output)

        self.register_predictor(model_name, predictor)

    def predict(self, model_name: str, features: list[float]) -> dict:
        if model_name not in self._models:
            available = ", ".join(sorted(self._models)) or "<none>"
            raise KeyError(f"Unknown model '{model_name}'. Available: {available}")

        value = self._models[model_name](features)
        return {
            "model": model_name,
            "prediction": value,
        }

    # ------------------------------------------------------------------
    # Feature store integration
    # ------------------------------------------------------------------

    @staticmethod
    def _feature_row_to_list(row: Any) -> list[float]:
        """Convert an EmployeeFeatureVector ORM row to an ordered float list."""
        defaults = {
            "avg_hours_per_shift": 0.0,
            "overtime_rate": 0.0,
            "approval_rate": 0.0,
            "clock_in_punctuality_score": 1.0,
            "shift_completion_rate": 0.0,
            "absence_count": 0,
            "avg_shift_length_hours": 0.0,
        }
        return [float(getattr(row, name, None) or defaults[name]) for name in FEATURE_VECTOR_ORDER]

    def get_features_from_store(
        self,
        employee_id: str,
        feature_window: str = "30d",
        db: Any = None,
    ) -> list[float] | None:
        """Return the ordered feature vector for an employee, or None if not yet computed."""
        from feature_store_models import EmployeeFeatureVector

        def _query(_db: Any) -> list[float] | None:
            row = (
                _db.query(EmployeeFeatureVector)
                .filter_by(employee_id=employee_id, feature_window=feature_window)
                .one_or_none()
            )
            return None if row is None else self._feature_row_to_list(row)

        if db is not None:
            return _query(db)

        from db_session import get_session_factory
        session_factory = get_session_factory()
        with session_factory() as _db:
            return _query(_db)

    # ------------------------------------------------------------------
    # Logged inference
    # ------------------------------------------------------------------

    def predict_with_logging(
        self,
        model_name: str,
        features: list[float],
        employee_id: str | None = None,
        tenant_id: str | None = None,
        db: Any = None,
    ) -> dict:
        """Run inference and optionally persist an InferenceLog row.

        Pass a live SQLAlchemy session via *db* to enable logging; omit it when
        logging is not needed (e.g. unit tests or lightweight callers).
        """
        t0 = time.perf_counter()
        result = self.predict(model_name, features)
        latency_ms = (time.perf_counter() - t0) * 1000

        if db is not None:
            from feature_store_models import InferenceLog
            try:
                db.add(InferenceLog(
                    model_name=model_name,
                    employee_id=employee_id,
                    tenant_id=tenant_id,
                    input_features=json.dumps(features),
                    prediction=result["prediction"],
                    latency_ms=round(latency_ms, 3),
                ))
                db.commit()
            except Exception:
                db.rollback()
                logger.exception(
                    "inference_log_failed model=%s employee=%s", model_name, employee_id
                )

        return {
            **result,
            "employee_id": employee_id,
            "latency_ms": round(latency_ms, 2),
        }

    def predict_from_store(
        self,
        model_name: str,
        employee_id: str,
        feature_window: str = "30d",
        tenant_id: str | None = None,
        db: Any = None,
    ) -> dict | None:
        """Fetch features from the store, then run logged inference.

        Returns None when no feature vector exists for *employee_id*.
        """
        features = self.get_features_from_store(employee_id, feature_window, db)
        if features is None:
            return None
        return self.predict_with_logging(
            model_name=model_name,
            features=features,
            employee_id=employee_id,
            tenant_id=tenant_id,
            db=db,
        )
