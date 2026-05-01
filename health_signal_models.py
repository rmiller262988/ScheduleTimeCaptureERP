from sqlalchemy import Column, Float, Integer, String

from db_base import Base


class TenantHealth(Base):
    __tablename__ = "tenant_health"

    tenant_id = Column(String, primary_key=True)
    usage_score = Column(Integer)
    export_success_rate = Column(Float)
    approval_latency_hours = Column(Float)