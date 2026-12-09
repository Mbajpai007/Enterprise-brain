"""
Seed script — populates PostgreSQL with dummy data:
  - 5 departments
  - 1 admin, 5 managers, 60 employees
  - 20 skills across categories
  - 8 projects
  - skill + project assignments for every employee

Run inside the backend container:
  docker exec -it enterprise_brain_backend python scripts/seed.py
"""

import sys
import os
import uuid
import random
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.db.session import SessionLocal, engine, Base
from app.models.department import Department
from app.models.user import User, UserRole
from app.models.skill import Skill, EmployeeSkill
from app.models.project import Project, EmployeeProject, ProjectStatus
from app.models.audit_log import AuditLog
from app.core.security import hash_password

# ── Seed data definitions ──────────────────────────────────────────────────

DEPARTMENTS = [
    {"name": "Engineering",      "description": "Software development and infrastructure"},
    {"name": "Product",          "description": "Product management and strategy"},
    {"name": "Data & AI",        "description": "Data science, ML, and AI research"},
    {"name": "Design",           "description": "UX/UI design and brand"},
    {"name": "Human Resources",  "description": "People operations and talent"},
]

SKILLS = [
    # Backend
    {"name": "Python",        "category": "Backend"},
    {"name": "FastAPI",       "category": "Backend"},
    {"name": "Django",        "category": "Backend"},
    {"name": "PostgreSQL",    "category": "Backend"},
    {"name": "REST API",      "category": "Backend"},
    # Frontend
    {"name": "React.js",      "category": "Frontend"},
    {"name": "TypeScript",    "category": "Frontend"},
    {"name": "Tailwind CSS",  "category": "Frontend"},
    {"name": "D3.js",         "category": "Frontend"},
    # AI/ML
    {"name": "LangChain",     "category": "AI/ML"},
    {"name": "LangGraph",     "category": "AI/ML"},
    {"name": "RAG",           "category": "AI/ML"},
    {"name": "Prompt Engineering", "category": "AI/ML"},
    {"name": "Vector Databases",   "category": "AI/ML"},
    # Data
    {"name": "Neo4j",         "category": "Data"},
    {"name": "SQL",           "category": "Data"},
    {"name": "Data Modeling", "category": "Data"},
    # DevOps
    {"name": "Docker",        "category": "DevOps"},
    {"name": "AWS",           "category": "DevOps"},
    {"name": "GitHub Actions","category": "DevOps"},
]

PROJECTS = [
    {"name": "Enterprise Brain MVP",      "status": ProjectStatus.ACTIVE,     "description": "Core AI assistant product"},
    {"name": "Skill Graph v2",            "status": ProjectStatus.ACTIVE,     "description": "Next-gen graph visualization"},
    {"name": "RAG Pipeline",              "status": ProjectStatus.PLANNING,   "description": "Document ingestion and retrieval"},
    {"name": "Mobile App",                "status": ProjectStatus.PLANNING,   "description": "Cross-platform mobile client"},
    {"name": "Calendar Integration",      "status": ProjectStatus.ACTIVE,     "description": "Microsoft/Google calendar sync"},
    {"name": "Slack Bot",                 "status": ProjectStatus.ON_HOLD,    "description": "Slack AI assistant bot"},
    {"name": "Admin Dashboard",           "status": ProjectStatus.COMPLETED,  "description": "Internal admin portal"},
    {"name": "SSO & Auth Overhaul",       "status": ProjectStatus.ACTIVE,     "description": "OAuth2 and SSO implementation"},
]

EMPLOYEE_NAMES = [
    "Aarav Sharma", "Priya Patel", "Rohan Mehta", "Anjali Singh", "Vikram Nair",
    "Sneha Reddy", "Arjun Kumar", "Deepika Iyer", "Karan Gupta", "Pooja Verma",
    "Rahul Joshi", "Nisha Kapoor", "Amit Tiwari", "Simran Bose", "Nikhil Rao",
    "Divya Malhotra", "Suresh Pillai", "Meera Desai", "Rajesh Pandey", "Kavya Nair",
    "Akash Sinha", "Shreya Banerjee", "Mohit Agarwal", "Priyanka Chakraborty", "Aditya Saxena",
    "Tanvi Mishra", "Varun Srivastava", "Ruchi Trivedi", "Gaurav Jain", "Neha Kulkarni",
    "Sanjay Dubey", "Pallavi Shukla", "Vivek Sharma", "Ananya Dey", "Harish Menon",
    "Swati Mukherjee", "Manish Yadav", "Riddhi Shah", "Tushar Ghosh", "Bhavna Kaur",
    "Chirag Solanki", "Lavanya Rajan", "Piyush Dixit", "Archana Bhatt", "Sumit Rawat",
    "Payal Rastogi", "Kunal Ahuja", "Seema Goswami", "Yash Tripathi", "Kritika Bajaj",
    "Deepak Chauhan", "Rupal Vyas", "Naveen Thakur", "Ishita Dasgupta", "Rohit Parekh",
    "Smita Jha", "Alok Patil", "Reena Soni", "Vikas Hegde", "Nandini Wagh",
]

MANAGER_NAMES = [
    "Manjari Bajpai",
    "Ravi Krishnamurthy",
    "Sunita Choudhury",
    "Arun Venkataraman",
    "Leela Nambiar",
]


def random_date(start_years_ago=3, end_years_ago=0):
    start = datetime.utcnow() - timedelta(days=start_years_ago * 365)
    end = datetime.utcnow() - timedelta(days=end_years_ago * 365)
    return start + timedelta(seconds=random.randint(0, int((end - start).total_seconds())))


def seed():
    print("Creating all tables...")
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        # ── 1. Departments (without manager_id first) ──────────────────────
        print("Seeding departments...")
        dept_objects = {}
        for d in DEPARTMENTS:
            dept = Department(id=str(uuid.uuid4()), name=d["name"], description=d["description"], created_at=datetime.utcnow())
            db.add(dept)
            dept_objects[d["name"]] = dept
        db.flush()

        # ── 2. Skills ──────────────────────────────────────────────────────
        print("Seeding skills...")
        skill_objects = {}
        for s in SKILLS:
            skill = Skill(id=str(uuid.uuid4()), name=s["name"], category=s["category"], created_at=datetime.utcnow())
            db.add(skill)
            skill_objects[s["name"]] = skill
        db.flush()

        # ── 3. Admin user ──────────────────────────────────────────────────
        print("Seeding admin user...")
        admin = User(
            id=str(uuid.uuid4()),
            name="Admin User",
            email="admin@enterprisebrain.com",
            password_hash=hash_password("Admin@1234"),
            role=UserRole.ADMIN,
            job_title="System Administrator",
            department_id=dept_objects["Human Resources"].id,
            is_active=True,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        db.add(admin)
        db.flush()

        # ── 4. Managers (one per department) ──────────────────────────────
        print("Seeding managers...")
        manager_objects = []
        dept_list = list(dept_objects.values())
        for i, name in enumerate(MANAGER_NAMES):
            first, last = name.split(" ", 1)
            email = f"{first.lower()}.{last.lower().replace(' ', '')}@enterprisebrain.com"
            mgr = User(
                id=str(uuid.uuid4()),
                name=name,
                email=email,
                password_hash=hash_password("Manager@1234"),
                role=UserRole.MANAGER,
                job_title="Engineering Manager" if i == 0 else "Team Lead",
                department_id=dept_list[i].id,
                is_active=True,
                created_at=random_date(3, 1),
                updated_at=datetime.utcnow(),
            )
            db.add(mgr)
            manager_objects.append((mgr, dept_list[i]))
        db.flush()

        # Set department managers
        for mgr, dept in manager_objects:
            dept.manager_id = mgr.id
        db.flush()

        # ── 5. Employees ───────────────────────────────────────────────────
        print("Seeding 60 employees...")
        employee_objects = []
        for i, name in enumerate(EMPLOYEE_NAMES):
            first, last = name.split(" ", 1)
            email = f"{first.lower()}.{last.lower().replace(' ', '')}@enterprisebrain.com"
            mgr, dept = manager_objects[i % len(manager_objects)]
            emp = User(
                id=str(uuid.uuid4()),
                name=name,
                email=email,
                password_hash=hash_password("Employee@1234"),
                role=UserRole.EMPLOYEE,
                job_title=random.choice([
                    "Software Engineer", "Senior Engineer", "Data Scientist",
                    "Product Manager", "UX Designer", "DevOps Engineer",
                    "ML Engineer", "Backend Developer", "Frontend Developer",
                ]),
                department_id=dept.id,
                manager_id=mgr.id,
                is_active=True,
                created_at=random_date(3, 0),
                updated_at=datetime.utcnow(),
            )
            db.add(emp)
            employee_objects.append(emp)
        db.flush()

        # ── 6. Assign skills to every user ─────────────────────────────────
        print("Assigning skills...")
        all_skills = list(skill_objects.values())
        all_users = [admin] + [m for m, _ in manager_objects] + employee_objects
        for user in all_users:
            assigned = random.sample(all_skills, k=random.randint(3, 7))
            for skill in assigned:
                db.add(EmployeeSkill(
                    id=str(uuid.uuid4()),
                    employee_id=user.id,
                    skill_id=skill.id,
                    proficiency_level=random.randint(1, 3),
                    years_experience=random.randint(0, 8),
                    created_at=datetime.utcnow(),
                ))
        db.flush()

        # ── 7. Projects ────────────────────────────────────────────────────
        print("Seeding projects...")
        project_objects = []
        for p in PROJECTS:
            proj = Project(
                id=str(uuid.uuid4()),
                name=p["name"],
                description=p["description"],
                status=p["status"],
                start_date=random_date(2, 1),
                end_date=random_date(0, 0) if p["status"] == ProjectStatus.COMPLETED else None,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            db.add(proj)
            project_objects.append(proj)
        db.flush()

        # ── 8. Assign employees to projects ────────────────────────────────
        print("Assigning employees to projects...")
        for proj in project_objects:
            members = random.sample(employee_objects, k=random.randint(4, 10))
            for idx, emp in enumerate(members):
                db.add(EmployeeProject(
                    id=str(uuid.uuid4()),
                    employee_id=emp.id,
                    project_id=proj.id,
                    role_in_project="Lead" if idx == 0 else "Contributor",
                    joined_at=random_date(1, 0),
                ))
        db.flush()

        # ── 9. Sample audit logs ───────────────────────────────────────────
        print("Seeding audit logs...")
        for _ in range(20):
            db.add(AuditLog(
                id=str(uuid.uuid4()),
                user_id=admin.id,
                action=random.choice(["CREATE_EMPLOYEE", "UPDATE_SKILL", "ASSIGN_PROJECT", "LOGIN"]),
                resource_type=random.choice(["User", "Skill", "Project"]),
                resource_id=str(uuid.uuid4()),
                details='{"note": "seeded by script"}',
                ip_address="127.0.0.1",
                created_at=random_date(1, 0),
            ))

        db.commit()
        print("\nSeed complete!")
        print(f"  Departments : {len(DEPARTMENTS)}")
        print(f"  Skills      : {len(SKILLS)}")
        print(f"  Users       : 1 admin + {len(MANAGER_NAMES)} managers + {len(EMPLOYEE_NAMES)} employees")
        print(f"  Projects    : {len(PROJECTS)}")
        print("\nDefault credentials:")
        print("  Admin   : admin@enterprisebrain.com / Admin@1234")
        print("  Manager : manjari.bajpai@enterprisebrain.com / Manager@1234")
        print("  Employee: aarav.sharma@enterprisebrain.com / Employee@1234")

    except Exception as e:
        db.rollback()
        print(f"Seed failed: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed()
