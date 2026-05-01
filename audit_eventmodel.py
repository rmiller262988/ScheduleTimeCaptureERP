from sqlalchemy import Column, DateTime, Integer, String

from db_base import Base


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(String)
    actor = Column(String)
    action = Column(String)
    entity = Column(String)
    entity_id = Column(String)
    timestamp = Column(DateTime)
    metadata_json = Column("metadata", String)