"""AI inference and feature store REST API.

Routes
──────
POST  /predict/{model_name}        – single synchronous inference
POST  /features/compute            – enqueue async feature computation
GET   /features/{employee_id}      – inspect stored feature vector
POST  /batch-predict               – enqueue async batch inference
GET   /models                      – list active entries in the model registry
GET   /inference-log/{employee_id} – recent inference history for an employee
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ai_service import AIServiceLayer
from auth import require_roles
from db_session import get_db
from feature_store_models import EmployeeFeatureVector, InferenceLog, ModelRegistryEntry

logger = logging.getLogger(__name__)
router = APIRouter()

# Module-level singleton exposed so startup code (or tests) can register models.
service = AIServiceLayer()


# ---------------------------------------------------------------------------
# Request / response schemas
# ---------------------------------------------------------------------------

class PredictRequest(BaseModel):
    features: list[float] = Field(..., description="Ordered feature values matching the model's input spec.")
    employee_id: str | None = None
    tenant_id: str | None = None


class ComputeFeaturesRequest(BaseModel):
    employee_ids: list[str] = Field(..., min_length=1)
    tenant_id: str | None = None
    window_days: int = Field(default=30, ge=1, le=365)


class BatchPredictRequest(BaseModel):
    model_name: str
    employee_ids: list[str] = Field(..., min_length=1)
    tenant_id: str | None = None
    feature_window: str = Field(default="30d")

    class Config:
        json_schema_extra = {
            "example": {
                "model_name": "labor_demand",
                "employee_ids": ["emp-001", "emp-002"],
                "feature_window": "30d",
            }
        }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.post("/predict/{model_name}", summary="Synchronous single-row inference")
def predict(
    model_name: str,
    payload: PredictRequest,
    _user=Depends(require_roles("manager", "admin")),
    db: Session = Depends(get_db),
):
    """Run synchronous inference against a registered model.

    The call is logged to *ai_inference_log* automatically when a DB session
    is available.  Pass an empty *features* list to trigger an informative 404.
    """
    try:
        result = service.predict_with_logging(
            model_name=model_name,
            features=payload.features,
            employee_id=payload.employee_id,
            tenant_id=payload.tenant_id,
            db=db,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return result


@router.post("/predict-from-store/{model_name}", summary="Inference using stored feature vector")
def predict_from_store(
    model_name: str,
    employee_id: str,
    feature_window: str = "30d",
    _user=Depends(require_roles("manager", "admin")),
    db: Session = Depends(get_db),
):
    """Fetch features from the feature store then run inference.

    Returns 404 if no feature vector exists yet — call ``/features/compute``
    first to materialise features.
    """
    try:
        result = service.predict_from_store(
            model_name=model_name,
            employee_id=employee_id,
            feature_window=feature_window,
            db=db,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if result is None:
        raise HTTPException(
            status_code=404,
            detail=(
                f"No feature vector found for employee '{employee_id}' "
                f"with window '{feature_window}'. Run /features/compute first."
            ),
        )
    return result


@router.post("/features/compute", summary="Enqueue async feature computation")
def trigger_feature_computation(
    payload: ComputeFeaturesRequest,
    _user=Depends(require_roles("manager", "admin")),
):
    """Enqueue a ``compute_employee_features`` Celery task for each employee.

    Returns immediately with a list of task IDs.  Poll Celery or consume the
    result backend to track completion.
    """
    from tasks_ai import compute_employee_features

    jobs = []
    for employee_id in payload.employee_ids:
        task = compute_employee_features.delay(
            employee_id=employee_id,
            tenant_id=payload.tenant_id,
            window_days=payload.window_days,
        )
        jobs.append({"employee_id": employee_id, "task_id": task.id})

    return {"enqueued": len(jobs), "jobs": jobs}


@router.get("/features/{employee_id}", summary="Inspect stored feature vector")
def get_employee_features(
    employee_id: str,
    feature_window: str = "30d",
    _user=Depends(require_roles("manager", "admin")),
    db: Session = Depends(get_db),
):
    row = (
        db.query(EmployeeFeatureVector)
        .filter_by(employee_id=employee_id, feature_window=feature_window)
        .one_or_none()
    )
    if row is None:
        raise HTTPException(
            status_code=404,
            detail=f"No feature vector for employee '{employee_id}' window '{feature_window}'.",
        )
    return {
        "employee_id": row.employee_id,
        "tenant_id": row.tenant_id,
        "feature_window": row.feature_window,
        "avg_hours_per_shift": row.avg_hours_per_shift,
        "overtime_rate": row.overtime_rate,
        "approval_rate": row.approval_rate,
        "clock_in_punctuality_score": row.clock_in_punctuality_score,
        "shift_completion_rate": row.shift_completion_rate,
        "absence_count": row.absence_count,
        "avg_shift_length_hours": row.avg_shift_length_hours,
        "computed_at": row.computed_at.isoformat() if row.computed_at else None,
    }


@router.post("/batch-predict", summary="Enqueue async batch inference")
def trigger_batch_predict(
    payload: BatchPredictRequest,
    _user=Depends(require_roles("manager", "admin")),
):
    """Schedule a ``run_batch_inference`` Celery task.

    Returns a single task ID; all employee inferences run inside that task and
    are written to *ai_inference_log* on completion.
    """
    from tasks_ai import run_batch_inference

    task = run_batch_inference.delay(
        model_name=payload.model_name,
        employee_ids=payload.employee_ids,
        tenant_id=payload.tenant_id,
        feature_window=payload.feature_window,
    )
    return {
        "task_id": task.id,
        "model_name": payload.model_name,
        "employee_count": len(payload.employee_ids),
        "feature_window": payload.feature_window,
    }


@router.get("/models", summary="List active model registry entries")
def list_models(
    _user=Depends(require_roles("manager", "admin")),
    db: Session = Depends(get_db),
):
    rows = db.query(ModelRegistryEntry).filter_by(is_active=True).all()
    return {
        "models": [
            {
                "model_name": r.model_name,
                "version": r.version,
                "output_type": r.output_type,
                "artifact_path": r.artifact_path,
                "registered_at": r.registered_at.isoformat() if r.registered_at else None,
            }
            for r in rows
        ]
    }


@router.get("/inference-log/{employee_id}", summary="Recent inference history for an employee")
def get_inference_log(
    employee_id: str,
    limit: int = 20,
    _user=Depends(require_roles("manager", "admin")),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(InferenceLog)
        .filter_by(employee_id=employee_id)
        .order_by(InferenceLog.inferred_at.desc())
        .limit(limit)
        .all()
    )
    return {
        "employee_id": employee_id,
        "entries": [
            {
                "id": r.id,
                "model_name": r.model_name,
                "model_version": r.model_version,
                "prediction": r.prediction,
                "confidence": r.confidence,
                "latency_ms": r.latency_ms,
                "inferred_at": r.inferred_at.isoformat() if r.inferred_at else None,
            }
            for r in rows
        ],
    }
