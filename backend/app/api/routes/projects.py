from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Optional, List
from pydantic import BaseModel
from datetime import datetime
import uuid

from app.api.deps import get_db, get_current_user
from app.models.user import User
from app.models.project import Project, EmployeeProject, ProjectStatus
from app.schemas.project import ProjectRead, ProjectDetailRead, ProjectMemberRead
from app.services.graph_sync import sync_project_to_neo4j, sync_employee_project_to_neo4j

router = APIRouter(prefix="/projects", tags=["Projects"])


class ProjectCreate(BaseModel):
    name: str
    description: Optional[str] = None
    status: ProjectStatus = ProjectStatus.ACTIVE


class ProjectAssignMember(BaseModel):
    user_id: str
    role_in_project: str = "Contributor"


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(
    proj_in: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    name = proj_in.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Project name is required")
    existing = db.query(Project).filter(func.lower(Project.name) == name.lower()).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"Project '{name}' already exists")

    proj = Project(
        id=str(uuid.uuid4()),
        name=name,
        description=(proj_in.description or "").strip() or None,
        status=proj_in.status,
        start_date=datetime.utcnow(),
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    db.add(proj)
    db.commit()
    db.refresh(proj)
    sync_project_to_neo4j(proj)

    return ProjectRead(
        id=proj.id,
        name=proj.name,
        description=proj.description,
        status=proj.status.value,
        start_date=proj.start_date,
        end_date=proj.end_date,
        member_count=0,
    )


@router.post("/{project_id}/members", response_model=ProjectMemberRead, status_code=status.HTTP_201_CREATED)
def assign_project_member(
    project_id: str,
    body: ProjectAssignMember,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    user = db.query(User).filter(User.id == body.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Employee not found")

    existing = (
        db.query(EmployeeProject)
        .filter(EmployeeProject.project_id == project_id, EmployeeProject.employee_id == body.user_id)
        .first()
    )
    if existing:
        existing.role_in_project = body.role_in_project.strip() or "Contributor"
        db.commit()
        ep = existing
    else:
        ep = EmployeeProject(
            id=str(uuid.uuid4()),
            employee_id=user.id,
            project_id=project.id,
            role_in_project=body.role_in_project.strip() or "Contributor",
            joined_at=datetime.utcnow(),
        )
        db.add(ep)
        db.commit()
        db.refresh(ep)

    sync_employee_project_to_neo4j(user.id, project.id, ep.role_in_project, str(ep.joined_at))

    return ProjectMemberRead(
        user_id=user.id,
        name=user.name,
        email=user.email,
        job_title=user.job_title,
        role_in_project=ep.role_in_project or "Contributor",
        joined_at=ep.joined_at,
    )


@router.get("", response_model=List[ProjectRead])
def list_projects(
    status_filter: Optional[ProjectStatus] = Query(None, alias="status", description="Filter by status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Project)
    if status_filter:
        query = query.filter(Project.status == status_filter)

    projects = query.order_by(Project.name).all()
    results = []

    for p in projects:
        count = db.query(func.count(EmployeeProject.id)).filter(EmployeeProject.project_id == p.id).scalar()
        results.append(
            ProjectRead(
                id=p.id,
                name=p.name,
                description=p.description,
                status=p.status.value,
                start_date=p.start_date,
                end_date=p.end_date,
                member_count=count or 0,
            )
        )
    return results


@router.get("/{project_id}", response_model=ProjectDetailRead)
def get_project_detail(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )

    members_data = []
    for ep in project.members:
        u = ep.employee
        members_data.append(
            ProjectMemberRead(
                user_id=u.id,
                name=u.name,
                email=u.email,
                job_title=u.job_title,
                role_in_project=ep.role_in_project or "Contributor",
                joined_at=ep.joined_at,
            )
        )

    return ProjectDetailRead(
        id=project.id,
        name=project.name,
        description=project.description,
        status=project.status.value,
        start_date=project.start_date,
        end_date=project.end_date,
        member_count=len(members_data),
        members=members_data,
    )
