from sqlalchemy import Column, Date, Integer, String

from db_base import Base


class DemandSignal(Base):
    __tablename__ = "demand_signals"

    id = Column(Integer, primary_key=True)
    tenant_id = Column(String)
    location = Column(String)
    date = Column(Date)
    units = Column(Integer)
    source = Column(String)  # sales, orders, historical
