"""
Ingest script for IBM HR Analytics Employee Attrition & Performance Dataset.
Reads backend/data/emp_attrition.csv (or downloads it if missing),
maps real organizational data to PostgreSQL, and optionally synchronizes to Neo4j.

Usage:
  python scripts/ingest_ibm_hr.py [--limit 150] [--sync-neo4j]
  python scripts/ingest_ibm_hr.py --all --sync-neo4j
"""

import sys
import os
import csv
import uuid
import random
import argparse
import urllib.request
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.db.session import SessionLocal, engine, Base
from app.models.department import Department
from app.models.user import User, UserRole
from app.models.skill import Skill, EmployeeSkill
from app.models.project import Project, EmployeeProject, ProjectStatus
from app.models.audit_log import AuditLog
from app.models.document import Document
from app.core.security import hash_password

# Official IBM GitHub Raw CSV
DATASET_URL = "https://raw.githubusercontent.com/IBM/employee-attrition-aif360/master/data/emp_attrition.csv"
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
DATA_FILE = os.path.join(DATA_DIR, "emp_attrition.csv")

# Deterministic name pools (used if Faker is unavailable or for consistent cross-platform generation)
FIRST_NAMES_FEMALE = [
    "Emma", "Olivia", "Sophia", "Ava", "Isabella", "Mia", "Amelia", "Harper", "Evelyn", "Abigail",
    "Emily", "Elizabeth", "Mila", "Ella", "Avery", "Sofia", "Camila", "Aria", "Scarlett", "Victoria",
    "Madison", "Luna", "Grace", "Chloe", "Penelope", "Layla", "Riley", "Zoey", "Nora", "Lily",
    "Eleanor", "Hannah", "Lillian", "Addison", "Aubrey", "Ellie", "Stella", "Natalie", "Zoe", "Leah",
    "Hazel", "Violet", "Aurora", "Savannah", "Audrey", "Brooklyn", "Bella", "Claire", "Skylar", "Lucy"
]

FIRST_NAMES_MALE = [
    "Liam", "Noah", "Oliver", "James", "Elijah", "William", "Henry", "Lucas", "Benjamin", "Theodore",
    "Mateo", "Levi", "Sebastian", "Daniel", "Jack", "Alexander", "Owen", "Asher", "Samuel", "Ethan",
    "Leo", "Jackson", "Mason", "Ezra", "John", "Hudson", "Luca", "David", "Joseph", "Julian",
    "Luke", "Anthony", "Isaac", "Dylan", "Wyatt", "Carter", "Julian", "Jayden", "Gabriel", "Thomas",
    "Caleb", "Christopher", "Miles", "Matthew", "Andrew", "Lincoln", "Nathan", "Joshua", "Maverick", "Christian"
]

LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez",
    "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin",
    "Lee", "Perez", "Thompson", "White", "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson",
    "Walker", "Young", "Allen", "King", "Wright", "Scott", "Torres", "Nguyen", "Hill", "Flores",
    "Green", "Adams", "Nelson", "Baker", "Hall", "Rivera", "Campbell", "Mitchell", "Carter", "Roberts"
]

# Enterprise-wide cross-functional skills shared across departments
SHARED_SKILLS = [
    ("Project Management", "Leadership & Operations"),
    ("Data Analysis", "Data & AI"),
    ("Strategic Communication", "Leadership & Operations"),
    ("Cross-Functional Collaboration", "Leadership & Operations"),
]

DEPARTMENTS_CONFIG = {
    "Research & Development": {
        "description": "Scientific research, product innovation, and clinical development",
        "skills": [
            ("Bioinformatics", "R&D"),
            ("Statistical Analysis", "Data & AI"),
            ("Python", "R&D"),
            ("Clinical Trial Design", "R&D"),
            ("Experimental Design", "R&D"),
            ("Machine Learning", "Data & AI"),
            ("Laboratory Automation", "R&D"),
            ("Data Modeling", "Data & AI"),
            ("Regulatory Documentation", "R&D"),
            ("R Programming", "Data & AI"),
        ],
        "projects": [
            ("AI-Powered Drug Target Screening", "Machine learning platform for accelerated compound screening", ProjectStatus.ACTIVE, ["Research & Development"]),
            ("NextGen Diagnostic Sensor Pipeline", "High-sensitivity sensor hardware and signal processing firmware", ProjectStatus.ACTIVE, ["Research & Development"]),
            ("Automated High-Throughput Assay System", "Robotic pipetting and imaging workflow for assay validation", ProjectStatus.COMPLETED, ["Research & Development"]),
            ("Clinical Data Hub & Biostatistics", "Secure cloud repository for multi-center clinical trial datasets", ProjectStatus.PLANNING, ["Research & Development"]),
        ]
    },
    "Sales": {
        "description": "Enterprise customer acquisition, client partnerships, and market growth",
        "skills": [
            ("B2B Solution Selling", "Sales"),
            ("Enterprise Account Management", "Sales"),
            ("CRM Strategy & Salesforce", "Sales"),
            ("Strategic Negotiation", "Sales"),
            ("Market & Competitive Analysis", "Sales"),
            ("Product Demonstrations", "Sales"),
            ("Pipeline Forecasting", "Sales"),
            ("Contract Closing", "Sales"),
        ],
        "projects": [
            ("Global Enterprise CRM Rollout", "Migration and unification of regional accounts into CRM v2", ProjectStatus.ACTIVE, ["Sales", "Human Resources"]),
            ("Strategic APAC Market Expansion", "Go-to-market plan and partner distribution channels across APAC", ProjectStatus.PLANNING, ["Sales"]),
            ("Healthcare Provider Partnership Program", "Direct institutional procurement channel for enterprise medical partners", ProjectStatus.ACTIVE, ["Sales", "Research & Development"]),
        ]
    },
    "Human Resources": {
        "description": "Talent acquisition, employee retention, culture, and organizational growth",
        "skills": [
            ("Talent Acquisition", "Human Resources"),
            ("People Analytics", "Human Resources"),
            ("Performance Management", "Human Resources"),
            ("Employee Relations & Retention", "Human Resources"),
            ("HR Compliance & Policy", "Human Resources"),
            ("Compensation & Benefits", "Human Resources"),
            ("Executive Coaching", "Human Resources"),
            ("Leadership Development", "Human Resources"),
        ],
        "projects": [
            ("People Analytics & Retention Initiative", "Predictive modeling and intervention framework for employee retention", ProjectStatus.ACTIVE, ["Human Resources"]),
            ("Global Onboarding & Talent Hub", "Unified digital onboarding experience for international hires", ProjectStatus.COMPLETED, ["Human Resources"]),
            ("Enterprise Leadership Mentorship Track", "Cross-departmental mentoring program for emerging tech leads", ProjectStatus.ACTIVE, ["Human Resources", "Research & Development", "Sales"]),
        ]
    }
}


def ensure_dataset():
    """Ensure the dataset CSV is present locally; download if not."""
    if os.path.exists(DATA_FILE):
        print(f"Dataset already present at {DATA_FILE}")
        return

    os.makedirs(DATA_DIR, exist_ok=True)
    print(f"Downloading IBM HR Analytics dataset from:\n  {DATASET_URL}")
    req = urllib.request.Request(DATASET_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req) as resp, open(DATA_FILE, "wb") as f:
        f.write(resp.read())
    print(f"Downloaded successfully to {DATA_FILE}")


def generate_person_name(emp_num: int, gender: str) -> tuple[str, str]:
    """Deterministically generate name based on employee number."""
    rng = random.Random(emp_num * 37 + 101)
    if gender.strip().lower() == "female":
        first = rng.choice(FIRST_NAMES_FEMALE)
    else:
        first = rng.choice(FIRST_NAMES_MALE)
    last = rng.choice(LAST_NAMES)
    return first, last


def ingest(limit: int | None = None, sync_neo4j_after: bool = False):
    ensure_dataset()

    print("\nResetting PostgreSQL tables...")
    from sqlalchemy import text
    with engine.begin() as conn:
        conn.execute(text("""
            DROP TABLE IF EXISTS audit_logs CASCADE;
            DROP TABLE IF EXISTS employee_projects CASCADE;
            DROP TABLE IF EXISTS employee_skills CASCADE;
            DROP TABLE IF EXISTS projects CASCADE;
            DROP TABLE IF EXISTS skills CASCADE;
            DROP TABLE IF EXISTS departments CASCADE;
            DROP TABLE IF EXISTS users CASCADE;
        """))
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        # 1. Create Departments
        print("Creating Departments...")
        dept_map: dict[str, Department] = {}
        for dept_name, config in DEPARTMENTS_CONFIG.items():
            dept = Department(
                id=str(uuid.uuid4()),
                name=dept_name,
                description=config["description"],
                created_at=datetime.utcnow()
            )
            db.add(dept)
            dept_map[dept_name] = dept
        db.flush()

        # 2. Create Skills
        print("Creating Skills...")
        skill_map: dict[str, Skill] = {}
        # Department-specific skills
        for dept_name, config in DEPARTMENTS_CONFIG.items():
            for skill_name, category in config["skills"]:
                if skill_name not in skill_map:
                    skill = Skill(
                        id=str(uuid.uuid4()),
                        name=skill_name,
                        category=category,
                        created_at=datetime.utcnow()
                    )
                    db.add(skill)
                    skill_map[skill_name] = skill
        # Cross-functional enterprise skills
        for skill_name, category in SHARED_SKILLS:
            if skill_name not in skill_map:
                skill = Skill(
                    id=str(uuid.uuid4()),
                    name=skill_name,
                    category=category,
                    created_at=datetime.utcnow()
                )
                db.add(skill)
                skill_map[skill_name] = skill
        db.flush()

        # 3. Create Admin User (for auto-login and administration)
        print("Creating default Admin User...")
        admin = User(
            id=str(uuid.uuid4()),
            name="Admin User",
            email="admin@enterprisebrain.com",
            password_hash=hash_password("Admin@1234"),
            role=UserRole.ADMIN,
            job_title="Executive HR Administrator",
            department_id=dept_map["Human Resources"].id,
            is_active=True,
            created_at=datetime.utcnow() - timedelta(days=365 * 3),
            updated_at=datetime.utcnow(),
        )
        db.add(admin)
        db.flush()

        # 4. Read IBM HR dataset
        print(f"Reading {DATA_FILE}...")
        with open(DATA_FILE, mode="r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            all_rows = list(reader)

        if limit and limit > 0:
            print(f"Limiting to first {limit} records (out of {len(all_rows)} total)...")
            rows = all_rows[:limit]
        else:
            print(f"Processing all {len(all_rows)} records...")
            rows = all_rows

        # 5. Create Users (distinguishing Managers and Employees)
        print("Creating Users from IBM HR records...")
        dept_managers: dict[str, list[User]] = {k: [] for k in dept_map}
        dept_employees: dict[str, list[tuple[User, dict]]] = {k: [] for k in dept_map}

        email_counts: dict[str, int] = {}

        # Pre-compute password hashes once (bcrypt is computationally heavy)
        emp_password_hash = hash_password("Employee@1234")
        mgr_password_hash = hash_password("Manager@1234")

        for row in rows:
            emp_num = int(row["EmployeeNumber"])
            gender = row.get("Gender", "Male")
            dept_name = row["Department"]
            job_role = row["JobRole"]
            job_level = int(row.get("JobLevel", 1))
            total_years = int(row.get("TotalWorkingYears", 3))
            years_at_co = int(row.get("YearsAtCompany", 1))
            attrition = row.get("Attrition", "No")

            if dept_name not in dept_map:
                continue

            first_name, last_name = generate_person_name(emp_num, gender)
            base_email = f"{first_name.lower()}.{last_name.lower()}"
            if base_email in email_counts:
                email_counts[base_email] += 1
                email = f"{base_email}{email_counts[base_email]}@enterprisebrain.com"
            else:
                email_counts[base_email] = 1
                email = f"{base_email}@enterprisebrain.com"

            # Managers: JobLevel >= 4 or role is Manager/Director
            is_mgr = (job_level >= 4) or ("Manager" in job_role) or ("Director" in job_role)
            user_role = UserRole.MANAGER if is_mgr else UserRole.EMPLOYEE

            created_date = datetime.utcnow() - timedelta(days=max(30, years_at_co * 365))

            user = User(
                id=str(uuid.uuid4()),
                name=f"{first_name} {last_name}",
                email=email,
                password_hash=mgr_password_hash if is_mgr else emp_password_hash,
                role=user_role,
                job_title=job_role,
                department_id=dept_map[dept_name].id,
                is_active=(attrition != "Yes"),
                created_at=created_date,
                updated_at=datetime.utcnow(),
            )
            db.add(user)

            if is_mgr:
                dept_managers[dept_name].append(user)
            else:
                dept_employees[dept_name].append((user, row))

        db.flush()

        # 6. Establish Manager Hierarchy & Department Heads
        print("Setting up reporting hierarchy...")
        for dept_name, dept in dept_map.items():
            mgrs = dept_managers[dept_name]
            emps = dept_employees[dept_name]

            # If no manager in dept, elevate the first employee
            if not mgrs and emps:
                fallback_mgr = emps[0][0]
                fallback_mgr.role = UserRole.MANAGER
                mgrs.append(fallback_mgr)

            if mgrs:
                # Top manager becomes department head
                dept.manager_id = mgrs[0].id
                # Top manager reports to Executive Admin (connects departments to executive hierarchy)
                mgrs[0].manager_id = admin.id

                # Other managers report to top manager
                for m in mgrs[1:]:
                    m.manager_id = mgrs[0].id

                # Assign employees to one of the managers in their department
                for idx, (emp, _) in enumerate(emps):
                    assigned_mgr = mgrs[idx % len(mgrs)]
                    emp.manager_id = assigned_mgr.id

        db.flush()

        # 7. Assign Skills to Users based on Department & Experience
        print("Assigning department skills to employees...")
        all_created_users = db.query(User).all()
        shared_skill_objs = [skill_map[s_name] for s_name, _ in SHARED_SKILLS]

        for user in all_created_users:
            if user.role == UserRole.ADMIN:
                continue

            dept_name = None
            for d_name, d_obj in dept_map.items():
                if d_obj.id == user.department_id:
                    dept_name = d_name
                    break

            if not dept_name:
                continue

            dept_skills = [skill_map[s_name] for s_name, _ in DEPARTMENTS_CONFIG[dept_name]["skills"]]
            rng = random.Random(hash(user.id))

            # Pick 3 to 5 domain skills + 1 to 2 shared enterprise skills
            k_dept = min(len(dept_skills), rng.randint(3, 5))
            k_shared = min(len(shared_skill_objs), rng.randint(1, 2))
            assigned_skills = rng.sample(dept_skills, k=k_dept) + rng.sample(shared_skill_objs, k=k_shared)

            for skill in assigned_skills:
                prof = 3 if user.role == UserRole.MANAGER else rng.randint(1, 3)
                exp = rng.randint(1, 10)
                emp_skill = EmployeeSkill(
                    id=str(uuid.uuid4()),
                    employee_id=user.id,
                    skill_id=skill.id,
                    proficiency_level=prof,
                    years_experience=exp,
                    created_at=datetime.utcnow()
                )
                db.add(emp_skill)

        db.flush()

        # 8. Create Projects & Assign Team Members
        print("Creating Projects and assigning team members...")
        all_projects = []
        for dept_name, config in DEPARTMENTS_CONFIG.items():
            for proj_name, proj_desc, proj_status, target_dept_names in config["projects"]:
                proj = Project(
                    id=str(uuid.uuid4()),
                    name=proj_name,
                    description=proj_desc,
                    status=proj_status,
                    start_date=datetime.utcnow() - timedelta(days=random.randint(60, 400)),
                    end_date=datetime.utcnow() - timedelta(days=10) if proj_status == ProjectStatus.COMPLETED else None,
                    created_at=datetime.utcnow()
                )
                db.add(proj)

                # Eligible members pool from all participating departments
                eligible_depts = [dept_map[d] for d in target_dept_names if d in dept_map]
                eligible_dept_ids = {d.id for d in eligible_depts}
                candidate_users = [u for u in all_created_users if u.department_id in eligible_dept_ids and u.role != UserRole.ADMIN]
                all_projects.append((proj, candidate_users))
        db.flush()

        for proj, candidate_users in all_projects:
            if not candidate_users:
                continue
            rng = random.Random(hash(proj.id))
            team_size = min(len(candidate_users), rng.randint(5, 10))
            team = rng.sample(candidate_users, k=team_size)
            for idx, member in enumerate(team):
                role_in_proj = "Lead" if idx == 0 else "Core Contributor"
                db.add(EmployeeProject(
                    id=str(uuid.uuid4()),
                    employee_id=member.id,
                    project_id=proj.id,
                    role_in_project=role_in_proj,
                    joined_at=proj.start_date or datetime.utcnow()
                ))

        # 9. Audit Logs
        print("Generating audit logs...")
        for _ in range(25):
            db.add(AuditLog(
                id=str(uuid.uuid4()),
                user_id=admin.id,
                action=random.choice(["INGEST_DATASET", "UPDATE_ORG_STRUCTURE", "ASSIGN_PROJECT", "SYNC_GRAPH"]),
                resource_type=random.choice(["User", "Department", "Skill", "Project"]),
                resource_id=str(uuid.uuid4()),
                details='{"source": "IBM HR Analytics Dataset"}',
                ip_address="127.0.0.1",
                created_at=datetime.utcnow() - timedelta(hours=random.randint(1, 48))
            ))

        db.commit()

        user_count = db.query(User).count()
        skill_count = db.query(Skill).count()
        proj_count = db.query(Project).count()
        dept_count = db.query(Department).count()

        print("\n=======================================================")
        print("IBM HR Analytics Ingestion Complete!")
        print("=======================================================")
        print(f"  Departments : {dept_count}")
        print(f"  Users       : {user_count} (Admin + Managers + Employees)")
        print(f"  Skills      : {skill_count}")
        print(f"  Projects    : {proj_count}")
        print("-------------------------------------------------------")
        print("Credentials:")
        print("  Admin   : admin@enterprisebrain.com / Admin@1234")
        print("  Password for any other employee: Employee@1234 or Manager@1234")
        print("=======================================================\n")

    except Exception as e:
        db.rollback()
        print(f"Ingestion failed: {e}")
        raise
    finally:
        db.close()

    if sync_neo4j_after:
        print("Triggering Neo4j sync (with clean wipe)...")
        from scripts.sync_neo4j import sync_to_neo4j
        sync_to_neo4j(clean_first=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest IBM HR Analytics dataset into Enterprise Brain.")
    parser.add_argument("--limit", type=int, default=150, help="Number of records to ingest (default: 150, use --all for all 1470)")
    parser.add_argument("--all", action="store_true", help="Ingest all 1,470 records from dataset")
    parser.add_argument("--sync-neo4j", action="store_true", help="Automatically sync to Neo4j after ingestion")
    args = parser.parse_args()

    limit_val = None if args.all else args.limit
    ingest(limit=limit_val, sync_neo4j_after=args.sync_neo4j)
