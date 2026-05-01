"""SQLAlchemy models for the AI feature store, model registry, and inference audit log.

Three tables:
  - ai_employee_features   : computed feature vectors per employee / time window
  - ai_model_registry      : versioned model metadata and artifact pointers
  - ai_inference_log       : per-call inference audit trail
"""

from __future__ import annotations

from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String
from sqlalchemy.sql import func

from db_base import Base


class EmployeeFeatureVector(Base):
    """Computed feature snapshot for a single employee over a rolling time window.

    Features are recomputed by the ``compute_employee_features`` Celery task and
    upserted here.  Consumers should call the task before running inference when
    staleness matters.
    """

    __tablename__ = "ai_employee_features"

    id = Column(Integer, primary_key=True)
    employee_id = Column(String, nullable=False, index=True)
    tenant_id = Column(String, nullable=True, index=True)
    # e.g. "7d", "30d", "90d" – unique index keeps one row per (employee, window)
    feature_window = Column(String, nullable=False, default="30d")

    # Derived from time_entries in the chosen window
    avg_hours_per_shift = Column(Float, nullable=True)
    overtime_rate = Column(Float, nullable=True)       # fraction of shifts with > 8 h
    approval_rate = Column(Float, nullable=True)       # approved / completed shifts
    clock_in_punctuality_score = Column(Float, nullable=True)  # 0‒1; 1.0 = always on time
    shift_completion_rate = Column(Float, nullable=True)       # completed / scheduled
    absence_count = Column(Integer, nullable=True)
    avg_shift_length_hours = Column(Float, nullable=True)

    computed_at = Column(DateTime, server_default=func.now())


class ModelRegistryEntry(Base):
    """Versioned catalogue of model definitions.

    PyTorch weights are loaded externally, but the registry records what artifact
    path to load, which features it expects, and whether it is the active version.
    """

    __tablename__ = "ai_model_registry"

    id = Column(Integer, primary_key=True)
    model_name = Column(String, nullable=False, index=True)
    version = Column(String, nullable=False, default="1.0.0")
    artifact_path = Column(String, nullable=True)         # e.g. "models/labor_demand_v1.pt"
    # JSON-serialised ordered list of feature names the model expects as input
    input_features = Column(String, nullable=True)
    # "regression" | "binary_classification"
    output_type = Column(String, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    registered_at = Column(DateTime, server_default=func.now())


class InferenceLog(Base):
    """Immutable log of every prediction call.

    Captures the full input feature vector and prediction result so that model
    behaviour can be audited, retrained, and monitored over time.
    """

    __tablename__ = "ai_inference_log"

    id = Column(Integer, primary_key=True)
    model_name = Column(String, nullable=False, index=True)
    model_version = Column(String, nullable=True)
    employee_id = Column(String, nullable=True, index=True)
    tenant_id = Column(String, nullable=True, index=True)
    input_features = Column(String, nullable=True)   # JSON float list
    prediction = Column(Float, nullable=True)
    confidence = Column(Float, nullable=True)        # optional probability / score
    latency_ms = Column(Float, nullable=True)
    inferred_at = Column(DateTime, server_default=func.now())
