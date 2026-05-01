from datetime import datetime

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from db_base import Base
from db_models import Employee, PayrollExport, TimeEntry


def test_sqlite_schema_create_and_basic_insert_query() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        employee = Employee(
            employee_id="E100",
            pay_type="hourly",
            base_rate=25,
            external_paychex_id=None,
            external_workday_id="WD-100",
        )
        session.add(employee)
        session.flush()

        time_entry = TimeEntry(
            employee_id="E100",
            clock_in=datetime(2026, 4, 1, 8, 0, 0),
            clock_out=datetime(2026, 4, 1, 16, 0, 0),
            approved=True,
        )
        session.add(time_entry)
        session.commit()

    with Session(engine) as session:
        employees = session.query(Employee).all()
        entries = session.query(TimeEntry).all()
        assert len(employees) == 1
        assert employees[0].employee_id == "E100"
        assert len(entries) == 1
        assert entries[0].approved is True


def test_sqlite_payroll_export_status_persistence() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        export = PayrollExport(vendor="adp", period="2026-04", status="PENDING")
        session.add(export)
        session.commit()

        saved = session.query(PayrollExport).filter_by(vendor="adp").one()
        assert saved.period == "2026-04"
        assert saved.status == "PENDING"