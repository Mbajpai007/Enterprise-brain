from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional
from pydantic import BaseModel
from datetime import datetime
import uuid

from app.api.deps import get_db, get_current_user
from app.models.user import User
from app.models.department import Department
from app.schemas.department import DepartmentRead
from app.schemas.user import UserRead
from app.services.graph_sync import sync_department_to_neo4j

router = APIRouter(prefix="/departments", tags=["Departments"])


class DepartmentCreate(BaseModel):
    name: str
    description: Optional[str] = None
    manager_id: Optional[str] = None


@router.post("", response_model=DepartmentRead, status_code=status.HTTP_201_CREATED)
def create_department(
    dept_in: DepartmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    name = dept_in.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Department name is required")
    existing = db.query(Department).filter(func.lower(Department.name) == name.lower()).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"Department '{name}' already exists")

    clean_mgr = dept_in.manager_id.strip() if dept_in.manager_id and dept_in.manager_id.strip() else None
    dept = Department(
        id=str(uuid.uuid4()),
        name=name,
        description=(dept_in.description or "").strip() or None,
        manager_id=clean_mgr,
        created_at=datetime.utcnow(),
    )
    db.add(dept)
    db.commit()
    db.refresh(dept)
    sync_department_to_neo4j(dept)

    return DepartmentRead(
        id=dept.id,
        name=dept.name,
        description=dept.description,
        manager_id=dept.manager_id,
        manager_name=dept.manager.name if dept.manager else None,
        employee_count=0,
    )


@router.get("", response_model=List[DepartmentRead])
def list_departments(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    departments = db.query(Department).all()
    results = []

    for d in departments:
        emp_count = db.query(func.count(User.id)).filter(User.department_id == d.id, User.is_active == True).scalar()
        results.append(
            DepartmentRead(
                id=d.id,
                name=d.name,
                description=d.description,
                manager_id=d.manager_id,
                manager_name=d.manager.name if d.manager else None,
                employee_count=emp_count or 0,
            )
        )
    return results


@router.get("/{department_id}/members", response_model=List[UserRead])
def get_department_members(
    department_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dept = db.query(Department).filter(Department.id == department_id).first()
    if not dept:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Department not found",
        )

    users = db.query(User).filter(User.department_id == department_id, User.is_active == True).all()
    return [
        UserRead(
            id=u.id,
            name=u.name,
            email=u.email,
            role=u.role.value,
            job_title=u.job_title,
            department_id=u.department_id,
            manager_id=u.manager_id,
            department_name=dept.name,
            manager_name=u.manager.name if u.manager else None,
            is_active=u.is_active,
            created_at=u.created_at,
        )
        for u in users
    ]
