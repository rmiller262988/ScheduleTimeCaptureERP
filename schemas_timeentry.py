from datetime import datetime

from pydantic import BaseModel


class TimeEntryCreate(BaseModel):
    employee_id: str
    clock_in: datetime

class TimeEntryClose(BaseModel):
    clock_out: datetime