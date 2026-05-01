from sqlalchemy import JSON, Boolean, Column, DateTime, Integer, String

from db_base import Base


class AutonomousAction(Base):
    __tablename__ = "autonomous_actions"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(String)
    action_type = Column(String)
    proposal = Column(JSON)
    approved = Column(Boolean, default=False)
    executed_at = Column(DateTime, nullable=True)