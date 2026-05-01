"""Celery tasks for AI feature computation and batch inference.

Task topology
─────────────
compute_employee_features   – derive feature vector for a single employee from
                               time_entries and upsert into ai_employee_features.
run_batch_inference         – run predictions for a list of employees using their
                               stored feature vectors and write to ai_inference_log.
refresh_all_features        – fan-out version of compute_employee_features that
                               enqueues one sub-task per active employee.  Designed
                               to be driven by Celery Beat on a nightly schedule.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from tasks_celery_app import celery

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _safe_hours(entry) -> float:
    """Return shift length in hours, or 0 if clock_out is missing."""
    if entry.clock_out is None or entry.clock_in is None:
        return 0.0
    delta = entry.clock_out - entry.clock_in
    return delta.total_seconds() / 3600.0


# ---------------------------------------------------------------------------
# Feature computation
# ---------------------------------------------------------------------------

@celery.task(bind=True, autoretry_for=(Exception,), retry_kwargs={"max_retries": 3})
def compute_employee_features(
    self,
    employee_id: str,
    tenant_id: str | None = None,
    window_days: int = 30,
) -> dict:
    """Compute and upsert the feature vector for *employee_id*.

    Reads raw time entries from the DB, derives seven scalar features, and
    upserts an EmployeeFeatureVector row.  Safe to re-run; duplicate runs
    overwrite rather than duplicate.
    """
    from db_models import TimeEntry
    from db_session import get_session_factory
    from feature_store_models import EmployeeFeatureVector

    session_factory = get_session_factory()
    with session_factory() as db:
        cutoff = datetime.now(timezone.utc) - timedelta(days=window_days)

        entries: list = (
            db.query(TimeEntry)
            .filter(
                TimeEntry.employee_id == employee_id,
                TimeEntry.clock_in >= cutoff,
            )
            .all()
        )

        completed = [e for e in entries if e.clock_out is not None]
        approved = [e for e in completed if e.approved]

        total_completed = len(completed)
        total_entries = len(entries)

        avg_hours = (
            sum(_safe_hours(e) for e in completed) / total_completed
            if total_completed else 0.0
        )
        overtime_rate = (
            sum(1 for e in completed if _safe_hours(e) > 8.0) / total_completed
            if total_completed else 0.0
        )
        approval_rate = len(approved) / total_completed if total_completed else 0.0
        shift_completion_rate = total_completed / total_entries if total_entries else 0.0
        absence_count = total_entries - total_completed

        feature_window = f"{window_days}d"
        existing = (
            db.query(EmployeeFeatureVector)
            .filter_by(employee_id=employee_id, feature_window=feature_window)
            .one_or_none()
        )
        now = datetime.now(timezone.utc)
        if existing:
            existing.tenant_id = tenant_id
            existing.avg_hours_per_shift = avg_hours
            existing.overtime_rate = overtime_rate
            existing.approval_rate = approval_rate
            existing.shift_completion_rate = shift_completion_rate
            existing.absence_count = absence_count
            existing.avg_shift_length_hours = avg_hours
            existing.computed_at = now
        else:
            db.add(EmployeeFeatureVector(
                employee_id=employee_id,
                tenant_id=tenant_id,
                feature_window=feature_window,
                avg_hours_per_shift=avg_hours,
                overtime_rate=overtime_rate,
                approval_rate=approval_rate,
                clock_in_punctuality_score=1.0,   # default; can be computed when schedule data is available
                shift_completion_rate=shift_completion_rate,
                absence_count=absence_count,
                avg_shift_length_hours=avg_hours,
                computed_at=now,
            ))
        db.commit()

    logger.info(
        "feature_computation_complete employee=%s window=%s entries=%d",
        employee_id, feature_window, total_entries,
    )
    return {
        "employee_id": employee_id,
        "tenant_id": tenant_id,
        "feature_window": feature_window,
        "entry_count": total_entries,
        "features_computed": 7,
    }


# ---------------------------------------------------------------------------
# Batch inference
# ---------------------------------------------------------------------------

@celery.task(bind=True, autoretry_for=(Exception,), retry_kwargs={"max_retries": 3})
def run_batch_inference(
    self,
    model_name: str,
    employee_ids: list[str],
    tenant_id: str | None = None,
    feature_window: str = "30d",
) -> dict:
    """Run inference for *employee_ids* using their stored feature vectors.

    Each employee that has a feature vector in the store gets a prediction
    written to ai_inference_log.  Employees with no stored vector are skipped
    and counted in *skipped*.

    The model is looked up from the module-level AIServiceLayer singleton.
    A stub average-of-features predictor is registered automatically when no
    model has been loaded; swap it for a PyTorch model via
    ``ai_routes.service.register_pytorch_model()`` at startup.
    """
    from ai_service import AIServiceLayer
    from db_session import get_session_factory

    service = AIServiceLayer()
    if model_name not in service._models:
        # Stub predictor: mean of features.  Replace with a real model in prod.
        service.register_predictor(
            model_name,
            lambda features: sum(features) / max(len(features), 1),
        )

    session_factory = get_session_factory()
    results: list[dict] = []
    skipped: list[str] = []

    with session_factory() as db:
        for employee_id in employee_ids:
            result = service.predict_from_store(
                model_name=model_name,
                employee_id=employee_id,
                feature_window=feature_window,
                tenant_id=tenant_id,
                db=db,
            )
            if result is None:
                skipped.append(employee_id)
            else:
                results.append(result)

    logger.info(
        "batch_inference_complete model=%s processed=%d skipped=%d",
        model_name, len(results), len(skipped),
    )
    return {
        "model_name": model_name,
        "feature_window": feature_window,
        "processed": len(results),
        "skipped": len(skipped),
        "skipped_ids": skipped,
    }


# ---------------------------------------------------------------------------
# Scheduled fan-out
# ---------------------------------------------------------------------------

@celery.task(bind=True)
def refresh_all_features(
    self,
    tenant_id: str | None = None,
    window_days: int = 30,
) -> dict:
    """Enqueue compute_employee_features for every active employee.

    Designed to be called by Celery Beat, e.g.::

        app.conf.beat_schedule = {
            "nightly-feature-refresh": {
                "task": "tasks_ai.refresh_all_features",
                "schedule": crontab(hour=2, minute=0),
            }
        }
    """
    from db_models import Employee
    from db_session import get_session_factory

    session_factory = get_session_factory()
    with session_factory() as db:
        employees: list = db.query(Employee).all()

    enqueued = 0
    for emp in employees:
        compute_employee_features.delay(
            employee_id=emp.employee_id,
            tenant_id=tenant_id,
            window_days=window_days,
        )
        enqueued += 1

    logger.info("feature_refresh_enqueued count=%d", enqueued)
    return {"enqueued": enqueued, "window_days": window_days}
