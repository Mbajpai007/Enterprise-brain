from typing import Optional
from sqlalchemy.orm import Session

from app.db.neo4j import get_neo4j_driver
from app.models.department import Department
from app.models.user import User
from app.models.skill import Skill, EmployeeSkill
from app.models.project import Project, EmployeeProject


def sync_department_to_neo4j(dept: Department) -> None:
    try:
        driver = get_neo4j_driver()
        with driver.session() as session:
            session.run(
                """
                MERGE (d:Department {id: $id})
                SET d.name = $name,
                    d.description = $description
                """,
                id=str(dept.id),
                name=dept.name,
                description=dept.description or "",
            )
            if dept.manager_id:
                session.run(
                    """
                    MATCH (d:Department {id: $dept_id})
                    MATCH (m:User {id: $manager_id})
                    MERGE (d)-[:MANAGED_BY]->(m)
                    """,
                    dept_id=str(dept.id),
                    manager_id=str(dept.manager_id),
                )
    except Exception as e:
        print(f"[GraphSync] sync_department warning: {e}")


def sync_skill_to_neo4j(skill: Skill) -> None:
    try:
        driver = get_neo4j_driver()
        with driver.session() as session:
            session.run(
                """
                MERGE (s:Skill {id: $id})
                SET s.name = $name,
                    s.category = $category
                """,
                id=str(skill.id),
                name=skill.name,
                category=skill.category or "",
            )
    except Exception as e:
        print(f"[GraphSync] sync_skill warning: {e}")


def sync_project_to_neo4j(proj: Project) -> None:
    try:
        driver = get_neo4j_driver()
        with driver.session() as session:
            status_val = proj.status.value if hasattr(proj.status, "value") else str(proj.status)
            session.run(
                """
                MERGE (p:Project {id: $id})
                SET p.name = $name,
                    p.status = $status,
                    p.description = $description
                """,
                id=str(proj.id),
                name=proj.name,
                status=status_val,
                description=proj.description or "",
            )
    except Exception as e:
        print(f"[GraphSync] sync_project warning: {e}")


def sync_user_to_neo4j(user: User) -> None:
    try:
        driver = get_neo4j_driver()
        role_val = user.role.value if hasattr(user.role, "value") else str(user.role)
        role_label = role_val.capitalize()
        with driver.session() as session:
            session.run(
                f"""
                MERGE (u:User {{id: $id}})
                SET u.name = $name,
                    u.email = $email,
                    u.role = $role,
                    u.job_title = $job_title,
                    u.is_active = $is_active
                SET u:{role_label}
                """,
                id=str(user.id),
                name=user.name,
                email=user.email,
                role=role_val,
                job_title=user.job_title or "",
                is_active=user.is_active,
            )
            if user.department_id:
                session.run(
                    """
                    MATCH (u:User {id: $user_id})
                    MATCH (d:Department {id: $dept_id})
                    MERGE (u)-[:BELONGS_TO]->(d)
                    """,
                    user_id=str(user.id),
                    dept_id=str(user.department_id),
                )
            if user.manager_id:
                session.run(
                    """
                    MATCH (u:User {id: $user_id})
                    MATCH (m:User {id: $manager_id})
                    MERGE (u)-[:REPORTS_TO]->(m)
                    """,
                    user_id=str(user.id),
                    manager_id=str(user.manager_id),
                )
    except Exception as e:
        print(f"[GraphSync] sync_user warning: {e}")


def sync_employee_skill_to_neo4j(
    employee_id: str,
    skill_id: str,
    proficiency_level: int,
    years_experience: int,
) -> None:
    try:
        driver = get_neo4j_driver()
        with driver.session() as session:
            session.run(
                """
                MATCH (u:User {id: $user_id})
                MATCH (s:Skill {id: $skill_id})
                MERGE (u)-[r:HAS_SKILL]->(s)
                SET r.proficiency_level = $proficiency,
                    r.years_experience = $years
                """,
                user_id=str(employee_id),
                skill_id=str(skill_id),
                proficiency=proficiency_level,
                years=years_experience,
            )
    except Exception as e:
        print(f"[GraphSync] sync_employee_skill warning: {e}")


def sync_employee_project_to_neo4j(
    employee_id: str,
    project_id: str,
    role_in_project: Optional[str] = "Contributor",
    joined_at: Optional[str] = "",
) -> None:
    try:
        driver = get_neo4j_driver()
        with driver.session() as session:
            session.run(
                """
                MATCH (u:User {id: $user_id})
                MATCH (p:Project {id: $project_id})
                MERGE (u)-[r:ASSIGNED_TO]->(p)
                SET r.role = $role,
                    r.joined_at = $joined_at
                """,
                user_id=str(employee_id),
                project_id=str(project_id),
                role=role_in_project or "Contributor",
                joined_at=str(joined_at or ""),
            )
    except Exception as e:
        print(f"[GraphSync] sync_employee_project warning: {e}")


def clear_neo4j_graph() -> None:
    try:
        driver = get_neo4j_driver()
        with driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")
    except Exception as e:
        print(f"[GraphSync] clear_neo4j_graph warning: {e}")


def sync_full_postgres_to_neo4j(db: Session, clean_first: bool = False) -> dict:
    driver = get_neo4j_driver()
    with driver.session() as session:
        if clean_first:
            session.run("MATCH (n) DETACH DELETE n")

        constraints = [
            "CREATE CONSTRAINT user_id_unique IF NOT EXISTS FOR (u:User) REQUIRE u.id IS UNIQUE;",
            "CREATE CONSTRAINT department_id_unique IF NOT EXISTS FOR (d:Department) REQUIRE d.id IS UNIQUE;",
            "CREATE CONSTRAINT skill_id_unique IF NOT EXISTS FOR (s:Skill) REQUIRE s.id IS UNIQUE;",
            "CREATE CONSTRAINT project_id_unique IF NOT EXISTS FOR (p:Project) REQUIRE p.id IS UNIQUE;",
        ]
        for cypher in constraints:
            session.run(cypher)

        departments = db.query(Department).all()
        for d in departments:
            session.run(
                """
                MERGE (dept:Department {id: $id})
                SET dept.name = $name,
                    dept.description = $description
                """,
                id=str(d.id),
                name=d.name,
                description=d.description or "",
            )

        users = db.query(User).all()
        for u in users:
            role_val = u.role.value if hasattr(u.role, "value") else str(u.role)
            role_label = role_val.capitalize()
            session.run(
                f"""
                MERGE (user:User {{id: $id}})
                SET user.name = $name,
                    user.email = $email,
                    user.role = $role,
                    user.job_title = $job_title,
                    user.is_active = $is_active
                SET user:{role_label}
                """,
                id=str(u.id),
                name=u.name,
                email=u.email,
                role=role_val,
                job_title=u.job_title or "",
                is_active=u.is_active,
            )

        for u in users:
            if u.department_id:
                session.run(
                    """
                    MATCH (u:User {id: $user_id})
                    MATCH (d:Department {id: $dept_id})
                    MERGE (u)-[:BELONGS_TO]->(d)
                    """,
                    user_id=str(u.id),
                    dept_id=str(u.department_id),
                )
            if u.manager_id:
                session.run(
                    """
                    MATCH (u:User {id: $user_id})
                    MATCH (m:User {id: $manager_id})
                    MERGE (u)-[:REPORTS_TO]->(m)
                    """,
                    user_id=str(u.id),
                    manager_id=str(u.manager_id),
                )

        for d in departments:
            if d.manager_id:
                session.run(
                    """
                    MATCH (d:Department {id: $dept_id})
                    MATCH (m:User {id: $manager_id})
                    MERGE (d)-[:MANAGED_BY]->(m)
                    """,
                    dept_id=str(d.id),
                    manager_id=str(d.manager_id),
                )

        skills = db.query(Skill).all()
        for s in skills:
            session.run(
                """
                MERGE (skill:Skill {id: $id})
                SET skill.name = $name,
                    skill.category = $category
                """,
                id=str(s.id),
                name=s.name,
                category=s.category or "",
            )

        emp_skills = db.query(EmployeeSkill).all()
        for es in emp_skills:
            session.run(
                """
                MATCH (u:User {id: $user_id})
                MATCH (s:Skill {id: $skill_id})
                MERGE (u)-[r:HAS_SKILL]->(s)
                SET r.proficiency_level = $proficiency,
                    r.years_experience = $years
                """,
                user_id=str(es.employee_id),
                skill_id=str(es.skill_id),
                proficiency=es.proficiency_level,
                years=es.years_experience,
            )

        projects = db.query(Project).all()
        for p in projects:
            status_val = p.status.value if hasattr(p.status, "value") else str(p.status)
            session.run(
                """
                MERGE (proj:Project {id: $id})
                SET proj.name = $name,
                    proj.status = $status,
                    proj.description = $description
                """,
                id=str(p.id),
                name=p.name,
                status=status_val,
                description=p.description or "",
            )

        emp_projects = db.query(EmployeeProject).all()
        for ep in emp_projects:
            session.run(
                """
                MATCH (u:User {id: $user_id})
                MATCH (p:Project {id: $project_id})
                MERGE (u)-[r:ASSIGNED_TO]->(p)
                SET r.role = $role,
                    r.joined_at = $joined_at
                """,
                user_id=str(ep.employee_id),
                project_id=str(ep.project_id),
                role=ep.role_in_project or "Contributor",
                joined_at=str(ep.joined_at) if ep.joined_at else "",
            )

        counts = session.run(
            """
            OPTIONAL MATCH (u:User) WITH count(DISTINCT u) AS users
            OPTIONAL MATCH (d:Department) WITH users, count(DISTINCT d) AS depts
            OPTIONAL MATCH (s:Skill) WITH users, depts, count(DISTINCT s) AS skills
            OPTIONAL MATCH (p:Project) WITH users, depts, skills, count(DISTINCT p) AS projects
            OPTIONAL MATCH ()-[r]->() WITH users, depts, skills, projects, count(r) AS rels
            RETURN users, depts, skills, projects, rels;
            """
        ).single()

        return {
            "users": counts["users"] if counts else 0,
            "departments": counts["depts"] if counts else 0,
            "skills": counts["skills"] if counts else 0,
            "projects": counts["projects"] if counts else 0,
            "relationships": counts["rels"] if counts else 0,
        }
