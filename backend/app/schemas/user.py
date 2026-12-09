from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime
from app.schemas.skill import EmployeeSkillRead


class UserBase(BaseModel):
    name: str
    email: EmailStr
    role: str
    job_title: Optional[str] = None
    department_id: Optional[str] = None


class UserRead(UserBase):
    id: str
    photo_url: Optional[str] = None
    manager_id: Optional[str] = None
    department_name: Optional[str] = None
    manager_name: Optional[str] = None
    is_active: bool
    created_at: datetime

    # Sensitive HR Fields (Protected by RBAC Privacy Guardrail SEC-STD-409)
    monthly_income: Optional[int] = None
    performance_rating: Optional[int] = None
    attrition_risk: Optional[str] = None
    hr_notes: Optional[str] = None
    is_compensation_masked: bool = False

    class Config:
        from_attributes = True


class UserDetailRead(UserRead):
    skills: List[EmployeeSkillRead] = []
    projects: List[dict] = []
    direct_reports_count: int = 0
