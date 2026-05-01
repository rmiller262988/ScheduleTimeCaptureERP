from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from audit import record_audit_event
from auth import get_current_username, require_roles
from db_models import TimeEntry
from db_session import get_db

router = APIRouter()


class ClockInRequest(BaseModel):
    employee_id: str


class ClockOutRequest(BaseModel):
    employee_id: str


@router.post("/clock-in")
def clock_in(
    data: ClockInRequest,
    _user=Depends(require_roles("employee", "manager", "admin")),
    username: str = Depends(get_current_username),
    db: Session = Depends(get_db),
):
    if data.employee_id != username:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You may only clock in for yourself",
        )
    entry = TimeEntry(employee_id=data.employee_id, clock_in=datetime.now(timezone.utc), approved=False)
    db.add(entry)
    db.commit()
    db.refresh(entry)
    record_audit_event(
        db,
        actor=username,
        action="time_entry.clock_in",
        entity="time_entry",
        entity_id=str(entry.id),
        metadata={"employee_id": entry.employee_id},
    )
    return {"status": "clocked-in", "entry_id": entry.id, "employee_id": entry.employee_id}


@router.post("/clock-out")
def clock_out(
    data: ClockOutRequest,
    _user=Depends(require_roles("employee", "manager", "admin")),
    username: str = Depends(get_current_username),
    db: Session = Depends(get_db),
):
    if data.employee_id != username:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You may only clock out for yourself",
        )
    open_entry: Any = (
        db.query(TimeEntry)
        .filter(TimeEntry.employee_id == data.employee_id, TimeEntry.clock_out.is_(None))
        .order_by(TimeEntry.clock_in.desc())
        .first()
    )
    if open_entry is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No open time entry found for employee",
        )

    open_entry.clock_out = datetime.now(timezone.utc)
    db.commit()
    record_audit_event(
        db,
        actor=username,
        action="time_entry.clock_out",
        entity="time_entry",
        entity_id=str(open_entry.id),
        metadata={"employee_id": open_entry.employee_id},
    )
    return {"status": "clocked-out", "entry_id": open_entry.id, "employee_id": open_entry.employee_id}


@router.get("/me")
def my_time_entries(
    _user=Depends(require_roles("employee", "manager", "admin")),
    username: str = Depends(get_current_username),
    db: Session = Depends(get_db),
):
    entries = (
        db.query(TimeEntry)
        .filter(TimeEntry.employee_id == username)
        .order_by(TimeEntry.clock_in.desc())
        .limit(20)
        .all()
    )
    return {
        "entries": [
            {
                "id": e.id,
                "employee_id": e.employee_id,
                "clock_in": e.clock_in.isoformat() if e.clock_in else None,
                "clock_out": e.clock_out.isoformat() if e.clock_out else None,
                "approved": e.approved,
            }
            for e in entries
        ]
    }


@router.get("/pending")
def pending_time_entries(
    _user=Depends(require_roles("manager", "admin")),
    db: Session = Depends(get_db),
):
    entries = (
        db.query(TimeEntry)
        .filter(TimeEntry.approved == False, TimeEntry.clock_out.isnot(None))  # noqa: E712
        .order_by(TimeEntry.clock_in.desc())
        .limit(50)
        .all()
    )
    return {
        "entries": [
            {
                "id": e.id,
                "employee_id": e.employee_id,
                "clock_in": e.clock_in.isoformat() if e.clock_in else None,
                "clock_out": e.clock_out.isoformat() if e.clock_out else None,
                "approved": e.approved,
            }
            for e in entries
        ]
    }


@router.post("/{entry_id}/approve")
def approve_time_entry(
    entry_id: int,
    _user=Depends(require_roles("manager", "admin")),
    username: str = Depends(get_current_username),
    db: Session = Depends(get_db),
):
    entry: Any = db.query(TimeEntry).filter(TimeEntry.id == entry_id).one_or_none()
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Time entry not found")
    entry.approved = True
    db.commit()
    record_audit_event(
        db,
        actor=username,
        action="time_entry.approve",
        entity="time_entry",
        entity_id=str(entry_id),
        metadata={"employee_id": entry.employee_id},
    )
    return {"approved": True, "entry_id": entry_id, "approver": username}


@router.post("/{entry_id}/reject")
def reject_time_entry(
    entry_id: int,
    _user=Depends(require_roles("manager", "admin")),
    username: str = Depends(get_current_username),
    db: Session = Depends(get_db),
):
    entry: Any = db.query(TimeEntry).filter(TimeEntry.id == entry_id).one_or_none()
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Time entry not found")
    employee_id = entry.employee_id
    db.delete(entry)
    db.commit()
    record_audit_event(
        db,
        actor=username,
        action="time_entry.reject",
        entity="time_entry",
        entity_id=str(entry_id),
        metadata={"employee_id": employee_id},
    )
    return {"rejected": True, "entry_id": entry_id, "approver": username}