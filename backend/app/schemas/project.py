from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


class ProjectMemberRead(BaseModel):
    user_id: str
    name: str
    email: str
    job_title: Optional[str] = None
    role_in_project: str
    joined_at: Optional[datetime] = None


class ProjectRead(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    status: str
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    member_count: int = 0

    class Config:
        from_attributes = True


class ProjectDetailRead(ProjectRead):
    members: List[ProjectMemberRead] = []
