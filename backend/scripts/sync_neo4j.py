"""
Sync script — reads PostgreSQL tables and populates the Neo4j knowledge graph.
Idempotent: Uses Cypher MERGE statements and unique constraints.

Run inside backend container:
  docker exec -it enterprise_brain_backend python scripts/sync_neo4j.py
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.db.session import SessionLocal
from app.db.neo4j import get_neo4j_driver, close_neo4j_driver
from app.models.department import Department
from app.models.user import User, UserRole
from app.models.skill import Skill, EmployeeSkill
from app.models.project import Project, EmployeeProject, ProjectStatus
from app.models.audit_log import AuditLog


def sync_to_neo4j(clean_first: bool = False):
    print("Connecting to PostgreSQL and Neo4j...")
    db = SessionLocal()
    driver = get_neo4j_driver()

    try:
        with driver.session() as session:
            if clean_first:
                print("Clearing existing nodes and relationships in Neo4j...")
                session.run("MATCH (n) DETACH DELETE n")

            # 1. Create Constraints / Indexes
            print("Ensuring unique constraints in Neo4j...")
            constraints = [
                "CREATE CONSTRAINT user_id_unique IF NOT EXISTS FOR (u:User) REQUIRE u.id IS UNIQUE;",
                "CREATE CONSTRAINT department_id_unique IF NOT EXISTS FOR (d:Department) REQUIRE d.id IS UNIQUE;",
                "CREATE CONSTRAINT skill_id_unique IF NOT EXISTS FOR (s:Skill) REQUIRE s.id IS UNIQUE;",
                "CREATE CONSTRAINT project_id_unique IF NOT EXISTS FOR (p:Project) REQUIRE p.id IS UNIQUE;",
            ]
            for cypher in constraints:
                session.run(cypher)

            # 2. Sync Departments
            departments = db.query(Department).all()
            print(f"Syncing {len(departments)} departments to Neo4j...")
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

            # 3. Sync Users
            users = db.query(User).all()
            print(f"Syncing {len(users)} users to Neo4j...")
            for u in users:
                role_label = u.role.value.capitalize()
                cypher = f"""
                    MERGE (user:User {{id: $id}})
                    SET user.name = $name,
                        user.email = $email,
                        user.role = $role,
                        user.job_title = $job_title,
                        user.is_active = $is_active
                    SET user:{role_label}
                """
                session.run(
                    cypher,
                    id=str(u.id),
                    name=u.name,
                    email=u.email,
                    role=u.role.value,
                    job_title=u.job_title or "",
                    is_active=u.is_active,
                )

            # 4. Sync Department Memberships & Manager relations
            print("Syncing Department and Manager relationships...")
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

            # 5. Sync Skills
            skills = db.query(Skill).all()
            print(f"Syncing {len(skills)} skills to Neo4j...")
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

            # 6. Sync Employee Skills
            emp_skills = db.query(EmployeeSkill).all()
            print(f"Syncing {len(emp_skills)} employee-skill relationships...")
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

            # 7. Sync Projects
            projects = db.query(Project).all()
            print(f"Syncing {len(projects)} projects to Neo4j...")
            for p in projects:
                session.run(
                    """
                    MERGE (proj:Project {id: $id})
                    SET proj.name = $name,
                        proj.status = $status,
                        proj.description = $description
                    """,
                    id=str(p.id),
                    name=p.name,
                    status=p.status.value,
                    description=p.description or "",
                )

            # 8. Sync Project Allocations
            emp_projects = db.query(EmployeeProject).all()
            print(f"Syncing {len(emp_projects)} employee-project relationships...")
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

            # Verification Counts
            counts = session.run(
                """
                MATCH (u:User) WITH count(u) AS users
                MATCH (d:Department) WITH users, count(d) AS depts
                MATCH (s:Skill) WITH users, depts, count(s) AS skills
                MATCH (p:Project) WITH users, depts, skills, count(p) AS projects
                MATCH ()-[r]->() WITH users, depts, skills, projects, count(r) AS rels
                RETURN users, depts, skills, projects, rels;
                """
            ).single()

            print("\n" + "=" * 50)
            print("Neo4j Knowledge Graph Sync Successful!")
            print(f"  Users Nodes        : {counts['users']}")
            print(f"  Departments Nodes  : {counts['depts']}")
            print(f"  Skills Nodes       : {counts['skills']}")
            print(f"  Projects Nodes     : {counts['projects']}")
            print(f"  Total Relationships: {counts['rels']}")
            print("=" * 50)

    except Exception as e:
        print(f"Sync failed: {e}")
        raise
    finally:
        db.close()
        close_neo4j_driver()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Sync PostgreSQL data to Neo4j knowledge graph.")
    parser.add_argument("--clean", action="store_true", help="Wipe all existing Neo4j nodes and relations before syncing")
    args = parser.parse_args()
    sync_to_neo4j(clean_first=args.clean)
