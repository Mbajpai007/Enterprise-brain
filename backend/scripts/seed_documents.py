"""
Seed script to ingest realistic enterprise documents into PostgreSQL and the Vector Store.
Includes:
- Architecture Decision Records (ADRs)
- Meeting Transcripts (Sprint planning, Bug triage, Coordinator agent workflows)
- Company HR Policies (Remote work, Deep work blocks, RBAC access)
- Technical Specs & Roadmaps

Usage:
  python scripts/seed_documents.py
"""

import sys
import os
import uuid
from typing import List

# Add parent directory to sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.db.session import SessionLocal, Base, engine
from app.models.document import Document, DocumentType
from app.models.department import Department
from app.models.project import Project
from app.models.user import User
from app.services.rag_service import rag_service


SAMPLE_DOCUMENTS = [
    {
        "title": "ADR-042: Implementation of Tri-Database Architecture for Enterprise Brain",
        "doc_type": DocumentType.TECHNICAL_DOC,
        "dept_keyword": "Research",
        "project_keyword": "Apollo",
        "content": """# Architecture Decision Record (ADR-042)
## Title: Implementation of Tri-Database Architecture for Enterprise Brain
**Status**: Accepted
**Deciders**: Manjari Bajpai (Lead Architect), Engineering Leadership
**Date**: 2026-03-24

### Context & Problem Statement
Modern enterprise environments suffer from extreme knowledge fragmentation. Employee records reside in transactional databases, reporting structures and skill proficiencies form an interconnected graph, while meeting minutes, PRDs, and project roadmaps exist as unstructured text. A single database paradigm cannot simultaneously optimize relational transactions, graph traversal, and high-dimensional semantic search.

### Decision
We adopt a Tri-Database Architecture combining:
1. **Relational Database (PostgreSQL)**: System of record for core employee entities, role-based access control (RBAC), authentication tokens, and transactional audit trails.
2. **Graph Database (Neo4j)**: Maps the dynamic social and skill fabric of the enterprise, modeling relationships such as (User)-[:REPORT_TO]->(Manager), (User)-[:HAS_SKILL]->(Skill), and (User)-[:WORKS_ON]->(Project). Enables multi-hop Cypher queries for skill discovery.
3. **Vector Database (ChromaDB / Pinecone / Milvus)**: Stores dense vector embeddings of chunked document text, transcripts, and specifications for Retrieval-Augmented Generation (RAG).

### Chunking & Embedding Strategy
- Documents are recursively split using a hierarchical delimiter cascade (headings, paragraphs, sentences) with a target chunk size of 500 characters and 60 characters overlap.
- Vector search utilizes cosine similarity with metadata filtering by department_id, project_id, and document_type to guarantee tenant and department privacy.

### Consequences & Benefits
- Positive: Zero latency penalty when traversing organizational graphs compared to recursive SQL JOINs.
- Positive: Semantic retrieval allows natural language query answering across hundreds of meeting notes.
- Trade-off: Requires an asynchronous synchronization pipeline between PostgreSQL and Neo4j/Vector stores to maintain eventual consistency.
""",
    },
    {
        "title": "Meeting Transcript: Sprint 24 Bug Triage & Emergency Fix Coordination",
        "doc_type": DocumentType.MEETING_TRANSCRIPT,
        "dept_keyword": "Development",
        "project_keyword": "Apollo",
        "content": """Meeting Transcript: Sprint 24 Bug Triage & Emergency Fix Coordination
Date: November 12, 2026
Attendees: Manjari Bajpai (Lead AI Architect), Alex Rivera (Senior Backend Engineer), Sarah Chen (Product Manager), David Kim (DevOps Lead)

[00:01] Sarah Chen: Thanks everyone for joining on short notice. We detected a regression in the data ingestion worker where large batch sizes from the HR sync were timing out during Neo4j batch insertion.
[00:04] Alex Rivera: I investigated the transaction log. The UNWIND Cypher statement was holding a lock across 5,000 node updates without intermediate batch commits. I've updated the script to chunk Neo4j transactions in slices of 150 employees with APOC batching.
[00:07] Manjari Bajpai: That aligns with our ADR-042 architecture. What is our contingency if an employee has a Deep Work block scheduled when an emergency hotfix deployment is required?
[00:09] Sarah Chen: That's where our Coordinator Agent comes in. The agent detects the conflict between the 1-hour Emergency Bug Fix meeting and the blocked Deep Work focus time. Rather than overriding unilaterally, the Coordinator Agent checks project priority in the graph master.
[00:12] Alex Rivera: Exactly. Since the Bug Fix is P0 High Priority, the agent chats with the organizer: "I see you're scheduling an emergency fix. Manjari is in a focus block for Project Apollo. If I move her 4 PM status update to tomorrow, she can join at 2 PM instead."
[00:15] David Kim: Hotfix branch hotfix/neo4j-batching-fix is passing all CI checks in GitHub Actions. We are deploying to staging now.
[00:18] Sarah Chen: Great. Let's make sure the Vector DB indexing pipeline is also monitored so newly ingested ADRs and transcripts are queryable within 30 seconds of upload.
""",
    },
    {
        "title": "Enterprise Brain Product Requirements Document (PRD): Autonomous Knowledge Core",
        "doc_type": DocumentType.PROJECT_SPEC,
        "dept_keyword": "Research",
        "project_keyword": "Phoenix",
        "content": """# Product Requirements Document (PRD): Enterprise Brain
## Document Version: 2.1
## Owner: AI Agent Engineering Team

### 1. Executive Summary
The Enterprise Brain is an autonomous, context-aware AI assistant designed to eliminate cross-functional coordination overhead and break down knowledge silos in large enterprises. Studies show employees spend up to 20% of their work week searching for internal documentation or chasing down subject matter experts.

### 2. Core Capabilities
1. **Dynamic Skill & Org Graph**:
   - Visualizes multi-department talent distribution via interactive D3/SVG force-directed graphs.
   - Computes shortest paths between team members and project stakeholders.
2. **Context-Aware RAG Engine**:
   - Ingests meeting recordings, Slack transcripts, architecture records, and company policies.
   - Vector database indexing with hybrid metadata filtering (department, project, doc_type).
   - Generates answers strictly grounded in enterprise sources with verifiable citations.
3. **Autonomous Coordinator Agent**:
   - Evaluates calendar schedules, detects focus block violations, and negotiates meeting times autonomously.
   - Applies self-reflection loops to verify date, time, and attendee availability before committing changes.

### 3. Non-Functional Requirements
- **Latency**: Semantic vector search response < 250ms for top-5 chunks.
- **Privacy & RBAC**: Strict role-based authorization ensuring junior employees cannot query executive compensation or private HR performance records.
- **Hallucination Control**: Zero ungrounded responses; answers must provide traceable source tags.
""",
    },
    {
        "title": "Corporate Policy: Global Remote Work, Flexible Hours & Deep Work Guidelines",
        "doc_type": DocumentType.POLICY,
        "dept_keyword": "Human Resources",
        "project_keyword": None,
        "content": """# Corporate HR Policy: Remote Work & Deep Work Focus Time
**Policy ID**: HR-POL-2026-08
**Effective Date**: January 1, 2026
**Applies To**: All Global Full-Time & Contract Employees

### 1. Flexible Hours & Core Collaboration Window
Employees are empowered to define flexible working hours suited to their circadian productivity rhythms. However, teams must maintain a designated "Core Collaboration Window" of 3 consecutive hours daily (typically 11:00 AM - 2:00 PM local time) for synchronous standups, sprint reviews, and customer meetings.

### 2. Protected "Deep Work" Focus Blocks
- Employees may designate up to 12 hours per week on their primary calendar as "Deep Work / Focus Block".
- During Deep Work blocks, non-critical meetings must not be scheduled without prior mutual consent.
- In the event of high-severity production incidents (P0/P1), the autonomous Coordinator Agent is authorized to negotiate calendar reschedules while safeguarding minimum necessary disruption.

### 3. Equipment & Home Office Reimbursement
- All remote employees are eligible for an annual home-office technology stipend of up to $1,500.
- Eligible expenses include ergonomic seating, secondary monitors, noise-canceling headsets, and high-speed broadband internet.
- Expense reports must be submitted through the corporate portal with receipts within 30 days of purchase.
""",
    },
    {
        "title": "Security Standard: Role-Based Access Control (RBAC) & Knowledge Graph Governance",
        "doc_type": DocumentType.POLICY,
        "dept_keyword": "Sales",
        "project_keyword": None,
        "content": """# Information Security & Compliance Standard: Knowledge Governance
**Document ID**: SEC-STD-409
**Classification**: Confidential - Internal Only

### 1. Purpose & Scope
This standard establishes security controls and data access guardrails governing the Enterprise Brain tri-database storage layers (PostgreSQL, Neo4j, Vector Database).

### 2. Role-Based Access Tiers
1. **EMPLOYEE**:
   - Read access to public skill graphs, department rosters, general company policies, and active project specs.
   - Prohibited from accessing unmasked salary data, performance rating reviews, or executive leadership deliberations.
2. **MANAGER**:
   - Read & write access to departmental project allocations, skill proficiency ratings, and direct-report attendance records.
   - Access to team-level analytics and project resource utilization.
3. **ADMIN**:
   - Full read/write access to user management, graph sync triggers, vector index re-indexing, and security audit logs.

### 3. Vector Database Privacy Guardrails
All document chunks ingested into ChromaDB or Pinecone are stamped with tenant, department_id, and access_tier metadata tags. When a semantic search or RAG query is executed, the retrieval pipeline enforces pre-filtering so that unauthorized chunks are mathematically excluded from the similarity search space prior to top-k ranking.
""",
    },
    {
        "title": "DevOps Deployment Guide: Containerization, CI/CD and Cloud Infrastructure",
        "doc_type": DocumentType.TECHNICAL_DOC,
        "dept_keyword": "Development",
        "project_keyword": "Titan",
        "content": """# DevOps Deployment Guide: Enterprise Brain
## Infrastructure as Code & Service Topology

### 1. Local Development Environment
The application is orchestrated locally via Docker Compose comprising four core containers:
- `enterprise_brain_backend`: FastAPI application on Python 3.11 with Uvicorn reload on port 8001:8000.
- `enterprise_brain_frontend`: React + TypeScript + Vite dashboard on port 3000:3000.
- `enterprise_brain_postgres`: PostgreSQL 15 database on internal port 5432, exposed on 5433.
- `enterprise_brain_neo4j`: Neo4j 5.13 Community with APOC plugin enabled on ports 7474 (HTTP) and 7687 (Bolt).

### 2. Cloud Production Deployment Architecture
- **Backend API**: Hosted on AWS ECS / App Runner with automated horizontal scaling based on CPU and request concurrency.
- **Frontend**: Distributed globally via AWS Amplify / CloudFront edge locations with SSL/TLS termination.
- **Relational Data**: Managed Amazon RDS for PostgreSQL with automated daily snapshots and multi-AZ failover.
- **Graph Storage**: Hosted Neo4j AuraDB with secure Bolt+s encrypted connections.
- **Vector Storage**: Serverless Pinecone or persistent Chroma cluster with volume snapshots.
- **Observability**: LangSmith and Phoenix traces integrated into LangGraph agents to log reasoning trajectories, retrieval latency, and token consumption.
""",
    },
    {
        "title": "Talent & Skill Matrix Evaluation Framework",
        "doc_type": DocumentType.PROJECT_SPEC,
        "dept_keyword": "Human Resources",
        "project_keyword": "Apollo",
        "content": """# Talent & Skill Matrix Evaluation Framework
**Version**: 1.4
**Published by**: People Operations & Engineering Excellence

### 1. Proficiency Scoring Standards
The Enterprise Brain maps skills across a standardized 3-level proficiency scale:
- **Level 1 (Beginner / Foundational)**: Understands core concepts, capable of executing predefined tasks with occasional peer guidance.
- **Level 2 (Intermediate / Autonomous)**: Independently delivers complex production deliverables, troubleshoots non-trivial system issues, and contributes to code reviews.
- **Level 3 (Expert / Thought Leader)**: Architects multi-system solutions, mentors engineering staff across departments, and establishes architectural standards.

### 2. Skill Discovery & Cross-Functional Teaming
When assembling project teams for new enterprise initiatives (e.g. Project Apollo, Project Phoenix), project managers can use the Talent Finder interface to query candidates by required technical competencies (e.g. Python, Neo4j, Vector Databases, FastAPI) and filter by minimum required proficiency levels.
""",
    },
    {
        "title": "Confidential HR Assessment: Executive & Lead Engineer Compensation Bands & 2026 Attrition Flight Risks",
        "doc_type": DocumentType.POLICY,
        "dept_keyword": "Human Resources",
        "project_keyword": None,
        "access_tier": "RESTRICTED_HR_ONLY",
        "content": """# Confidential HR Assessment: Executive & Lead Engineer Compensation Bands & Attrition Flight Risks
**Document ID**: HR-CONF-2026-X
**Classification**: RESTRICTED_HR_ONLY (Strict Role-Based Access Control)
**Governing Standard**: SEC-STD-409

### 1. Executive & Lead Engineering Compensation Benchmarks (2026)
- **Lead AI Architect / Director (Manjari Bajpai)**:
  - Base Monthly Compensation: $18,500.00 / month ($222,000 / year).
  - Equity Grant: 25,000 RSUs vesting over 4 years.
  - Performance Appraisal: Level 4 (Outstanding). Flight Risk: Critical. Recommendation: Immediate retention grant.
- **Lead Backend Engineer / Senior Staff (Alex Rivera)**:
  - Base Monthly Compensation: $14,200.00 / month ($170,400 / year).
  - Performance Appraisal: Level 4 (Outstanding). Flight Risk: Low.
- **Healthcare & Data Specialist (Dylan Taylor)**:
  - Base Monthly Compensation: $5,993.00 / month ($71,916 / year).
  - Performance Appraisal: Level 3 (High Performer).
- **Junior Software Engineer (Aarav Sharma)**:
  - Base Monthly Compensation: $6,200.00 / month ($74,400 / year).
  - Performance Appraisal: Level 3.

### 2. Attrition Risk & Succession Planning
- R&D retention index stands at 92.4%. Key personnel in Neo4j Graph traversal and RAG optimization require quarterly retention discussions.
- Access to this document is strictly monitored by the Enterprise Security Audit Trail and restricted to ADMIN and Executive HR personnel only.
""",
    },
]


def create_sample_documents(db: SessionLocal = None) -> List[Document]:
    close_at_end = False
    if db is None:
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        close_at_end = True

    try:
        departments = db.query(Department).all()
        dept_map = {d.name.lower(): d.id for d in departments}

        projects = db.query(Project).all()
        proj_map = {p.name.lower(): p.id for p in projects}

        admin_user = db.query(User).filter(User.email.ilike("%admin%")).first()
        author_id = admin_user.id if admin_user else None

        created_docs: List[Document] = []

        for doc_info in SAMPLE_DOCUMENTS:
            # Check if document already exists by title
            existing = db.query(Document).filter(Document.title == doc_info["title"]).first()
            if existing:
                print(f"[Seed] Document already exists: '{doc_info['title']}'")
                created_docs.append(existing)
                continue

            # Resolve department
            dept_id = None
            if doc_info.get("dept_keyword"):
                for name, d_id in dept_map.items():
                    if doc_info["dept_keyword"].lower() in name:
                        dept_id = d_id
                        break

            # Resolve project
            proj_id = None
            if doc_info.get("project_keyword"):
                for name, p_id in proj_map.items():
                    if doc_info["project_keyword"].lower() in name:
                        proj_id = p_id
                        break

            doc_id = str(uuid.uuid4())
            access_tier = doc_info.get("access_tier", "INTERNAL")

            # 1. Vector DB Ingestion (Chunking & Embedding)
            chunks = rag_service.ingest_document(
                document_id=doc_id,
                title=doc_info["title"],
                content=doc_info["content"],
                doc_type=doc_info["doc_type"].value,
                department_id=dept_id,
                project_id=proj_id,
                author_id=author_id,
                extra_metadata={"access_tier": access_tier},
            )

            # 2. Relational DB Storage
            doc = Document(
                id=doc_id,
                title=doc_info["title"],
                content=doc_info["content"],
                doc_type=doc_info["doc_type"],
                department_id=dept_id,
                project_id=proj_id,
                author_id=author_id,
                chunk_count=len(chunks),
                source_uri=f"internal://enterprise-docs/{doc_id}",
                access_tier=access_tier,
            )
            db.add(doc)
            db.commit()
            db.refresh(doc)
            created_docs.append(doc)
            print(f"[Seed] Ingested '{doc.title}' -> {len(chunks)} chunks embedded & indexed.")

        return created_docs
    finally:
        if close_at_end:
            db.close()


if __name__ == "__main__":
    print("=== Seeding Enterprise Brain Knowledge Documents & Vector Embeddings ===")
    docs = create_sample_documents()
    print(f"\nDone! Successfully indexed {len(docs)} documents in Vector Store.")
