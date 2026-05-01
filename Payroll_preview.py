from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from auth import get_current_username, require_roles
from db_models import Employee, TimeEntry
from db_session import get_db

router = APIRouter()


@router.get("/preview")
def payroll_preview(
    period: str,
    _user=Depends(require_roles("manager", "admin")),
    _username: str = Depends(get_current_username),
    db: Session = Depends(get_db),
):
    try:
        start = datetime.strptime(f"{period}-01", "%Y-%m-%d")
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="period must be in YYYY-MM format (e.g. 2026-04)",
        )
    if start.month == 12:
        end = datetime(start.year + 1, 1, 1)
    else:
        end = datetime(start.year, start.month + 1, 1)

    entries: list[Any] = (
        db.query(TimeEntry)
        .filter(TimeEntry.clock_in >= start, TimeEntry.clock_in < end, TimeEntry.clock_out.is_not(None))
        .all()
    )

    employees_index = {
        str(emp.employee_id): emp for emp in db.query(Employee).all() if emp.employee_id is not None
    }

    totals_by_employee: dict[str, float] = {}
    for entry in entries:
        if entry.clock_out is None:
            continue
        hours = (entry.clock_out - entry.clock_in).total_seconds() / 3600
        employee_id = str(entry.employee_id)
        totals_by_employee[employee_id] = totals_by_employee.get(employee_id, 0.0) + hours

    employees_payload = []
    for employee_id, total_hours in totals_by_employee.items():
        employee = employees_index.get(employee_id)
        raw_rate = getattr(employee, "base_rate", 0) if employee is not None else 0
        base_rate = float(raw_rate or 0)
        employees_payload.append(
            {
                "employee_id": employee_id,
                "hours": round(total_hours, 2),
                "base_rate": base_rate,
                "gross_estimate": round(total_hours * base_rate, 2),
            }
        )

    return {
        "period": period,
        "employees": employees_payload,
        "note": "Gross payroll only - taxes handled externally",
    }