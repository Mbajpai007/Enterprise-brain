from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Optional, List
from datetime import datetime
import uuid

from app.api.deps import get_db, get_current_user
from app.models.user import User
from app.models.skill import Skill, EmployeeSkill
from app.schemas.skill import SkillCreate, SkillRead, SkillExpertRead
from app.services.graph_sync import sync_skill_to_neo4j

router = APIRouter(prefix="/skills", tags=["Skills"])


@router.post("", response_model=SkillRead, status_code=status.HTTP_201_CREATED)
def create_skill(
    skill_in: SkillCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    name = skill_in.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Skill name is required")
    existing = db.query(Skill).filter(func.lower(Skill.name) == name.lower()).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"Skill '{name}' already exists")

    skill = Skill(
        id=str(uuid.uuid4()),
        name=name,
        category=(skill_in.category or "General").strip(),
        created_at=datetime.utcnow(),
    )
    db.add(skill)
    db.commit()
    db.refresh(skill)
    sync_skill_to_neo4j(skill)

    return SkillRead(
        id=skill.id,
        name=skill.name,
        category=skill.category,
        employee_count=0,
    )


@router.get("", response_model=List[SkillRead])
def list_skills(
    category: Optional[str] = Query(None, description="Filter by category, e.g. 'Backend', 'AI/ML'"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = (
        db.query(
            Skill.id,
            Skill.name,
            Skill.category,
            func.count(EmployeeSkill.id).label("employee_count"),
        )
        .outerjoin(EmployeeSkill, Skill.id == EmployeeSkill.skill_id)
        .group_by(Skill.id)
    )

    if category:
        query = query.filter(Skill.category == category)

    results = query.order_by(Skill.name).all()

    return [
        SkillRead(
            id=r.id,
            name=r.name,
            category=r.category,
            employee_count=r.employee_count,
        )
        for r in results
    ]


@router.get("/{skill_id}/experts", response_model=List[SkillExpertRead])
def get_skill_experts(
    skill_id: str,
    min_proficiency: int = Query(1, ge=1, le=3, description="Minimum proficiency level (1=Beginner, 2=Intermediate, 3=Expert)"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    skill = db.query(Skill).filter(Skill.id == skill_id).first()
    if not skill:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Skill not found",
        )

    records = (
        db.query(EmployeeSkill, User)
        .join(User, EmployeeSkill.employee_id == User.id)
        .filter(
            EmployeeSkill.skill_id == skill_id,
            EmployeeSkill.proficiency_level >= min_proficiency,
            User.is_active == True,
        )
        .order_by(
            EmployeeSkill.proficiency_level.desc(),
            EmployeeSkill.years_experience.desc(),
        )
        .all()
    )

    experts = []
    for es, u in records:
        experts.append(
            SkillExpertRead(
                user_id=u.id,
                name=u.name,
                email=u.email,
                job_title=u.job_title,
                department_name=u.department.name if u.department else None,
                proficiency_level=es.proficiency_level,
                years_experience=es.years_experience,
            )
        )
    return experts
