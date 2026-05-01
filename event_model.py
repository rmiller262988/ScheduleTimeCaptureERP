from sqlalchemy import JSON, Column, DateTime, Integer, String

from db_base import Base


class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(String)
    event_type = Column(String)
    payload = Column(JSON)
    created_at = Column(DateTime)