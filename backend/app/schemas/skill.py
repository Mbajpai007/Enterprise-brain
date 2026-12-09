from pydantic import BaseModel
from typing import Optional


class SkillBase(BaseModel):
    name: str
    category: Optional[str] = None


class SkillCreate(SkillBase):
    pass


class SkillRead(SkillBase):
    id: str
    employee_count: Optional[int] = 0

    class Config:
        from_attributes = True


class EmployeeSkillRead(BaseModel):
    skill_id: str
    skill_name: str
    category: Optional[str] = None
    proficiency_level: int
    years_experience: int

    class Config:
        from_attributes = True


class SkillExpertRead(BaseModel):
    user_id: str
    name: str
    email: str
    job_title: Optional[str] = None
    department_name: Optional[str] = None
    proficiency_level: int
    years_experience: int
