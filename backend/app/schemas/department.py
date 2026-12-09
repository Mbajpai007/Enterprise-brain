from pydantic import BaseModel
from typing import Optional


class DepartmentRead(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    manager_id: Optional[str] = None
    manager_name: Optional[str] = None
    employee_count: int = 0

    class Config:
        from_attributes = True
