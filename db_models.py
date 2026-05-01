from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String
from sqlalchemy.sql import func

from db_base import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    username = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    role = Column(String, default="employee", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    reset_token_hash = Column(String, nullable=True)
    reset_token_expires_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class Schedule(Base):
    __tablename__ = "schedules"

    id = Column(Integer, primary_key=True)
    location = Column(String, nullable=False)
    shift = Column(String, nullable=False)
    created_by = Column(String, nullable=False)
    created_at = Column(DateTime, server_default=func.now())

class Employee(Base):
    __tablename__ = "employees"

    id = Column(Integer, primary_key=True)
    employee_id = Column(String, unique=True, index=True)
    pay_type = Column(String)
    base_rate = Column(Integer)
    external_paychex_id = Column(String, nullable=True)
    external_workday_id = Column(String, nullable=True)

class TimeEntry(Base):
    __tablename__ = "time_entries"

    id = Column(Integer, primary_key=True)
    employee_id = Column(String, ForeignKey("employees.employee_id"))
    clock_in = Column(DateTime)
    clock_out = Column(DateTime)
    approved = Column(Boolean, default=False)
    created_at = Column(DateTime, server_default=func.now())


class Approval(Base):
    __tablename__ = "approvals"

    id = Column(Integer, primary_key=True)
    entity_type = Column(String)  # time_entry, payroll_export
    entity_id = Column(Integer)
    approver_id = Column(String)
    status = Column(String)  # PENDING, APPROVED, REJECTED
    approved_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class PayrollExport(Base):
    __tablename__ = "payroll_exports"

    id = Column(Integer, primary_key=True)
    vendor = Column(String)
    period = Column(String)
    status = Column(String)  # PENDING, SENT, ACCEPTED, FAILED
    external_reference = Column(String, nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class Skill(Base):
    __tablename__ = "skills"

    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True)

class EmployeeSkill(Base):
    __tablename__ = "employee_skills"

    id = Column(Integer, primary_key=True)
    employee_id = Column(String)
    skill_id = Column(Integer, ForeignKey("skills.id"))


class TenantMixin:
    tenant_id = Column(String, index=True, nullable=False)


class ManagerHierarchy(Base):
    __tablename__ = "manager_hierarchy"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(String, index=True)
    employee_id = Column(String)
    manager_id = Column(String)
    level = Column(Integer)  # 1 = direct manager

class ApprovalDelegation(Base):
    __tablename__ = "approval_delegations"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(String)
    from_user = Column(String)
    to_user = Column(String)
    start_date = Column(DateTime)
    end_date = Column(DateTime)


class Subscription(Base):
    __tablename__ = "subscriptions"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(String)
    plan = Column(String)
    status = Column(String, default="active")
    external_customer_id = Column(String, nullable=True)
    external_subscription_id = Column(String, unique=True, nullable=True)
    start_date = Column(DateTime)
    end_date = Column(DateTime, nullable=True)


class StripeWebhookEvent(Base):
    __tablename__ = "stripe_webhook_events"

    id = Column(Integer, primary_key=True)
    event_id = Column(String, unique=True, index=True, nullable=False)
    event_type = Column(String, nullable=True)
    processed_at = Column(DateTime, server_default=func.now())