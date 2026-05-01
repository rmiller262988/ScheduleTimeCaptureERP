from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from audit import record_audit_event
from auth import get_current_username, require_roles
from db_models import Schedule
from db_session import get_db

router = APIRouter()


class ScheduleCreateRequest(BaseModel):
    location: str
    shift: str


@router.get("/")
def list_schedules(
    _user=Depends(require_roles("manager", "admin")),
    db: Session = Depends(get_db),
):
    records = db.query(Schedule).order_by(Schedule.created_at.desc()).limit(50).all()
    return {
        "schedules": [
            {
                "id": r.id,
                "location": r.location,
                "shift": r.shift,
                "created_by": r.created_by,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in records
        ]
    }


@router.post("/")
def create_schedule(
    schedule: ScheduleCreateRequest,
    _user=Depends(require_roles("manager", "admin")),
    username: str = Depends(get_current_username),
    db: Session = Depends(get_db),
):
    record = Schedule(location=schedule.location, shift=schedule.shift, created_by=username)
    db.add(record)
    db.commit()
    db.refresh(record)
    record_audit_event(
        db,
        actor=username,
        action="schedule.create",
        entity="schedule",
        entity_id=str(record.id),
        metadata={"location": record.location, "shift": record.shift},
    )
    return {
        "created": True,
        "schedule": {
            "id": record.id,
            "location": record.location,
            "shift": record.shift,
            "created_by": record.created_by,
        },
    }