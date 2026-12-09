from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, status
from sqlalchemy.orm import Session
from sqlalchemy import or_, func
from typing import Optional, List
from pydantic import BaseModel, EmailStr
from datetime import datetime
import csv
import io
import uuid

from app.api.deps import get_db, get_current_user
from app.core.security import hash_password
from app.models.user import User, UserRole
from app.models.skill import EmployeeSkill, Skill
from app.models.project import EmployeeProject, Project, ProjectStatus
from app.models.department import Department
from app.schemas.user import UserRead, UserDetailRead
from app.schemas.skill import EmployeeSkillRead
from app.services.graph_sync import (
    sync_user_to_neo4j,
    sync_employee_skill_to_neo4j,
    sync_full_postgres_to_neo4j,
)

router = APIRouter(prefix="/users", tags=["Users"])


class UserSkillAssign(BaseModel):
    skill_id: str
    proficiency_level: int = 2
    years_experience: int = 2


class UserCreateRequest(BaseModel):
    name: str
    email: EmailStr
    password: str = "Demo@1234"
    role: UserRole = UserRole.EMPLOYEE
    job_title: Optional[str] = None
    department_id: Optional[str] = None
    manager_id: Optional[str] = None
    monthly_income: Optional[int] = None
    performance_rating: Optional[int] = 3
    attrition_risk: Optional[str] = "Low"
    hr_notes: Optional[str] = None
    skills: List[UserSkillAssign] = []


@router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(
    user_in: UserCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    email_clean = user_in.email.strip().lower()
    existing = db.query(User).filter(func.lower(User.email) == email_clean).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"An employee with email '{email_clean}' already exists.")

    dept_id = user_in.department_id.strip() if user_in.department_id and user_in.department_id.strip() else None
    mgr_id = user_in.manager_id.strip() if user_in.manager_id and user_in.manager_id.strip() else None

    u = User(
        id=str(uuid.uuid4()),
        name=user_in.name.strip(),
        email=email_clean,
        password_hash=hash_password(user_in.password or "Demo@1234"),
        role=user_in.role,
        job_title=(user_in.job_title or "").strip() or "Team Member",
        department_id=dept_id,
        manager_id=mgr_id,
        is_active=True,
        monthly_income=user_in.monthly_income,
        performance_rating=user_in.performance_rating,
        attrition_risk=user_in.attrition_risk,
        hr_notes=user_in.hr_notes,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )
    db.add(u)
    db.flush()

    for sk in user_in.skills:
        skill_obj = db.query(Skill).filter(Skill.id == sk.skill_id).first()
        if skill_obj:
            db.add(
                EmployeeSkill(
                    id=str(uuid.uuid4()),
                    employee_id=u.id,
                    skill_id=skill_obj.id,
                    proficiency_level=max(1, min(3, sk.proficiency_level)),
                    years_experience=max(0, sk.years_experience),
                    created_at=datetime.utcnow(),
                )
            )

    db.commit()
    db.refresh(u)

    sync_user_to_neo4j(u)
    for es in u.skills:
        sync_employee_skill_to_neo4j(u.id, es.skill_id, es.proficiency_level, es.years_experience)

    return UserRead(
        id=u.id,
        name=u.name,
        email=u.email,
        role=u.role.value,
        job_title=u.job_title,
        department_id=u.department_id,
        manager_id=u.manager_id,
        department_name=u.department.name if u.department else None,
        manager_name=u.manager.name if u.manager else None,
        is_active=u.is_active,
        created_at=u.created_at,
        monthly_income=u.monthly_income,
        performance_rating=u.performance_rating,
        attrition_risk=u.attrition_risk,
        hr_notes=u.hr_notes,
        is_compensation_masked=False,
    )


@router.post("/{user_id}/skills", response_model=EmployeeSkillRead, status_code=status.HTTP_201_CREATED)
def assign_skill_to_user(
    user_id: str,
    body: UserSkillAssign,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Employee not found")
    skill = db.query(Skill).filter(Skill.id == body.skill_id).first()
    if not skill:
        raise HTTPException(status_code=404, detail="Skill not found")

    existing = (
        db.query(EmployeeSkill)
        .filter(EmployeeSkill.employee_id == user_id, EmployeeSkill.skill_id == body.skill_id)
        .first()
    )
    if existing:
        existing.proficiency_level = max(1, min(3, body.proficiency_level))
        existing.years_experience = max(0, body.years_experience)
        db.commit()
        es = existing
    else:
        es = EmployeeSkill(
            id=str(uuid.uuid4()),
            employee_id=user.id,
            skill_id=skill.id,
            proficiency_level=max(1, min(3, body.proficiency_level)),
            years_experience=max(0, body.years_experience),
            created_at=datetime.utcnow(),
        )
        db.add(es)
        db.commit()
        db.refresh(es)

    sync_employee_skill_to_neo4j(user.id, skill.id, es.proficiency_level, es.years_experience)
    return EmployeeSkillRead(
        skill_id=skill.id,
        skill_name=skill.name,
        category=skill.category,
        proficiency_level=es.proficiency_level,
        years_experience=es.years_experience,
    )


@router.post("/import-csv")
async def import_employees_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Bulk import organization data (Departments, Employees, Managers, Skills, Projects)
    from a CSV file uploaded from the frontend, and sync everything to Neo4j.
    """
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded CSV file is empty.")

    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise HTTPException(status_code=400, detail="CSV file has no header row.")

    rows = list(reader)
    if not rows:
        raise HTTPException(status_code=400, detail="CSV file contains no employee rows.")

    dept_cache = {d.name.lower(): d for d in db.query(Department).all()}
    skill_cache = {s.name.lower(): s for s in db.query(Skill).all()}
    proj_cache = {p.name.lower(): p for p in db.query(Project).all()}
    user_cache = {u.email.lower(): u for u in db.query(User).all()}

    created_depts = 0
    created_skills = 0
    created_projects = 0
    created_users = 0
    updated_users = 0
    pending_managers = []

    for row in rows:
        # Normalize keys to lowercase
        r = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
        name = r.get("name") or r.get("employee_name") or ""
        email = (r.get("email") or "").lower()
        if not name or not email:
            continue

        # 1. Department
        dept_obj = None
        dept_name = r.get("department") or r.get("department_name") or ""
        if dept_name:
            if dept_name.lower() not in dept_cache:
                dept_obj = Department(
                    id=str(uuid.uuid4()),
                    name=dept_name,
                    description=r.get("department_description") or f"{dept_name} organizational division",
                    created_at=datetime.utcnow(),
                )
                db.add(dept_obj)
                db.flush()
                dept_cache[dept_name.lower()] = dept_obj
                created_depts += 1
            else:
                dept_obj = dept_cache[dept_name.lower()]

        # 2. User
        role_raw = (r.get("role") or "EMPLOYEE").upper()
        try:
            role_enum = UserRole(role_raw)
        except ValueError:
            role_enum = UserRole.EMPLOYEE

        income = int(r["monthly_income"]) if r.get("monthly_income", "").isdigit() else None
        perf = int(r["performance_rating"]) if r.get("performance_rating", "").isdigit() else 3
        attrition = r.get("attrition_risk") or "Low"
        hr_notes = r.get("hr_notes") or None
        job_title = r.get("job_title") or "Team Member"
        password = r.get("password") or "Demo@1234"

        if email in user_cache:
            u = user_cache[email]
            u.name = name
            u.role = role_enum
            u.job_title = job_title
            if dept_obj:
                u.department_id = dept_obj.id
            if income is not None:
                u.monthly_income = income
            u.performance_rating = perf
            u.attrition_risk = attrition
            if hr_notes:
                u.hr_notes = hr_notes
            u.updated_at = datetime.utcnow()
            updated_users += 1
        else:
            u = User(
                id=str(uuid.uuid4()),
                name=name,
                email=email,
                password_hash=hash_password(password),
                role=role_enum,
                job_title=job_title,
                department_id=dept_obj.id if dept_obj else None,
                is_active=True,
                monthly_income=income,
                performance_rating=perf,
                attrition_risk=attrition,
                hr_notes=hr_notes,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            db.add(u)
            db.flush()
            user_cache[email] = u
            created_users += 1

        if dept_obj and role_enum == UserRole.MANAGER and not dept_obj.manager_id:
            dept_obj.manager_id = u.id

        mgr_email = (r.get("manager_email") or "").lower()
        if mgr_email:
            pending_managers.append((u, mgr_email))

        # 3. Skills (format: Name:Category:Proficiency:Years;...)
        skills_raw = r.get("skills") or ""
        for entry in [x.strip() for x in skills_raw.split(";") if x.strip()]:
            parts = [p.strip() for p in entry.split(":")]
            s_name = parts[0]
            if not s_name:
                continue
            s_cat = parts[1] if len(parts) > 1 and parts[1] else "General"
            s_prof = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 2
            s_yrs = int(parts[3]) if len(parts) > 3 and parts[3].isdigit() else 2

            if s_name.lower() not in skill_cache:
                s_obj = Skill(
                    id=str(uuid.uuid4()),
                    name=s_name,
                    category=s_cat,
                    created_at=datetime.utcnow(),
                )
                db.add(s_obj)
                db.flush()
                skill_cache[s_name.lower()] = s_obj
                created_skills += 1
            else:
                s_obj = skill_cache[s_name.lower()]

            existing_es = (
                db.query(EmployeeSkill)
                .filter(EmployeeSkill.employee_id == u.id, EmployeeSkill.skill_id == s_obj.id)
                .first()
            )
            if not existing_es:
                db.add(
                    EmployeeSkill(
                        id=str(uuid.uuid4()),
                        employee_id=u.id,
                        skill_id=s_obj.id,
                        proficiency_level=max(1, min(3, s_prof)),
                        years_experience=max(0, s_yrs),
                        created_at=datetime.utcnow(),
                    )
                )

        # 4. Projects (format: ProjectName:Role:Status;...)
        projects_raw = r.get("projects") or ""
        for entry in [x.strip() for x in projects_raw.split(";") if x.strip()]:
            parts = [p.strip() for p in entry.split(":")]
            p_name = parts[0]
            if not p_name:
                continue
            p_role = parts[1] if len(parts) > 1 and parts[1] else "Contributor"
            p_status_raw = (parts[2] if len(parts) > 2 and parts[2] else "ACTIVE").upper()
            try:
                p_status = ProjectStatus(p_status_raw)
            except ValueError:
                p_status = ProjectStatus.ACTIVE

            if p_name.lower() not in proj_cache:
                p_obj = Project(
                    id=str(uuid.uuid4()),
                    name=p_name,
                    description=f"Strategic initiative: {p_name}",
                    status=p_status,
                    start_date=datetime.utcnow(),
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow(),
                )
                db.add(p_obj)
                db.flush()
                proj_cache[p_name.lower()] = p_obj
                created_projects += 1
            else:
                p_obj = proj_cache[p_name.lower()]

            existing_ep = (
                db.query(EmployeeProject)
                .filter(EmployeeProject.employee_id == u.id, EmployeeProject.project_id == p_obj.id)
                .first()
            )
            if not existing_ep:
                db.add(
                    EmployeeProject(
                        id=str(uuid.uuid4()),
                        employee_id=u.id,
                        project_id=p_obj.id,
                        role_in_project=p_role,
                        joined_at=datetime.utcnow(),
                    )
                )

    # Pass 2: Link manager relationships
    for emp_obj, mgr_email in pending_managers:
        mgr = user_cache.get(mgr_email)
        if mgr and mgr.id != emp_obj.id:
            emp_obj.manager_id = mgr.id

    db.commit()

    # Sync entire organization into Neo4j Knowledge Graph
    graph_stats = sync_full_postgres_to_neo4j(db, clean_first=False)

    return {
        "status": "success",
        "message": (
            f"Imported {created_users} new & {updated_users} updated employees, "
            f"{created_depts} departments, {created_skills} skills, {created_projects} projects "
            f"and synced to Neo4j Knowledge Graph."
        ),
        "created_users": created_users,
        "updated_users": updated_users,
        "created_departments": created_depts,
        "created_skills": created_skills,
        "created_projects": created_projects,
        "graph_stats": graph_stats,
    }


@router.get("", response_model=List[UserRead])
def list_users(
    department_id: Optional[str] = Query(None, description="Filter by department ID"),
    role: Optional[UserRole] = Query(None, description="Filter by role"),
    q: Optional[str] = Query(None, description="Search by name, email, or job title"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(User).filter(User.is_active == True)

    if department_id:
        query = query.filter(User.department_id == department_id)
    if role:
        query = query.filter(User.role == role)
    if q:
        search_pattern = f"%{q.strip()}%"
        query = query.filter(
            or_(
                User.name.ilike(search_pattern),
                User.email.ilike(search_pattern),
                User.job_title.ilike(search_pattern),
            )
        )

    users = query.offset(skip).limit(limit).all()

    results = []
    for u in users:
        # RBAC Privacy Guardrail Check (Thesis Challenge #2)
        can_view_sensitive = (
            current_user.role == UserRole.ADMIN
            or (current_user.role == UserRole.MANAGER and current_user.id == u.manager_id)
            or current_user.id == u.id
        )

        results.append(
            UserRead(
                id=u.id,
                name=u.name,
                email=u.email,
                role=u.role.value,
                job_title=u.job_title,
                department_id=u.department_id,
                manager_id=u.manager_id,
                department_name=u.department.name if u.department else None,
                manager_name=u.manager.name if u.manager else None,
                is_active=u.is_active,
                created_at=u.created_at,
                monthly_income=u.monthly_income if can_view_sensitive else None,
                performance_rating=u.performance_rating if can_view_sensitive else None,
                attrition_risk=u.attrition_risk if can_view_sensitive else None,
                hr_notes=u.hr_notes if (current_user.role == UserRole.ADMIN or (current_user.role == UserRole.MANAGER and current_user.id == u.manager_id)) else None,
                is_compensation_masked=not can_view_sensitive,
            )
        )
    return results


@router.get("/{user_id}", response_model=UserDetailRead)
def get_user_detail(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    # Collect skills
    skills_data = []
    for es in user.skills:
        skills_data.append(
            EmployeeSkillRead(
                skill_id=es.skill.id,
                skill_name=es.skill.name,
                category=es.skill.category,
                proficiency_level=es.proficiency_level,
                years_experience=es.years_experience,
            )
        )
    # Sort skills by proficiency desc
    skills_data.sort(key=lambda s: s.proficiency_level, reverse=True)

    # Collect projects
    projects_data = []
    for ep in user.projects:
        projects_data.append({
            "project_id": ep.project.id,
            "project_name": ep.project.name,
            "status": ep.project.status.value,
            "role_in_project": ep.role_in_project,
            "joined_at": str(ep.joined_at) if ep.joined_at else None,
        })

    can_view_sensitive = (
        current_user.role == UserRole.ADMIN
        or (current_user.role == UserRole.MANAGER and current_user.id == user.manager_id)
        or current_user.id == user.id
    )

    return UserDetailRead(
        id=user.id,
        name=user.name,
        email=user.email,
        role=user.role.value,
        job_title=user.job_title,
        department_id=user.department_id,
        manager_id=user.manager_id,
        department_name=user.department.name if user.department else None,
        manager_name=user.manager.name if user.manager else None,
        is_active=user.is_active,
        created_at=user.created_at,
        monthly_income=user.monthly_income if can_view_sensitive else None,
        performance_rating=user.performance_rating if can_view_sensitive else None,
        attrition_risk=user.attrition_risk if can_view_sensitive else None,
        hr_notes=user.hr_notes if (current_user.role == UserRole.ADMIN or (current_user.role == UserRole.MANAGER and current_user.id == user.manager_id)) else None,
        is_compensation_masked=not can_view_sensitive,
        skills=skills_data,
        projects=projects_data,
        direct_reports_count=len(user.direct_reports),
    )
