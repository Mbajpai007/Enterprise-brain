# Enterprise Brain

**Enterprise Brain** is an AI-powered autonomous organizational knowledge core built on a **Tri-Database Architecture** (PostgreSQL, Neo4j, and ChromaDB). It unifies structured HR/project data, an interactive organizational and skill knowledge graph, semantic document retrieval (RAG), Role-Based Access Control (RBAC) privacy guardrails, and an autonomous scheduling Coordinator Agent into a single full-stack web platform.

---

## Key Features

- **Tri-Database Architecture**
  - **PostgreSQL 15** - Relational system of record for employees, departments, skills, projects, calendar events, documents, JWT authentication, and audit logs.
  - **Neo4j 5.13 (with APOC)** - Dynamic organizational and skill knowledge graph modeling `REPORTS_TO`, `BELONGS_TO`, `MANAGED_BY`, `HAS_SKILL`, and `ASSIGNED_TO` relationships for multi-hop talent discovery.
  - **ChromaDB (with Persistent JSON fallback)** - Dense vector store indexing chunked ADRs, meeting transcripts, PRDs, and HR policies for cosine-similarity Retrieval-Augmented Generation (RAG).
- **Interactive Skill & Org Graph** - Force-directed D3.js graph visualization to explore reporting hierarchies, teams, projects, and skill clusters.
- **Knowledge Base & RAG Pipeline** - Upload/ingest documents, perform hierarchical semantic chunking and embeddings (OpenAI, Google Gemini, or deterministic offline local embeddings), and run metadata-filtered semantic Q&A.
- **Autonomous Coordinator Agent** - Detects calendar conflicts with protected **Deep Work** focus blocks, evaluates organizational and project priority via Neo4j, drafts reschedule proposals, and compiles morning briefings with pre-meeting RAG context.
- **Omni-Agent Floating Chat & RBAC Guardrails** - Context-aware assistant across all views backed by RBAC privacy enforcement (`SEC-STD-409`) that prevents unauthorized roles from accessing sensitive compensation, performance, or HR records while logging security audit events.
- **Talent Finder & Directories** - Search employees by skills/proficiency, browse employee, project, and department directories, and jump straight into graph focus mode.

---

## Tech Stack

| Layer | Technologies |
| --- | --- |
| **Backend** | Python 3.11, FastAPI, Uvicorn, SQLAlchemy 2, Alembic, Pydantic v2, JWT (`python-jose`, `passlib`/`bcrypt`) |
| **Frontend** | React 19, TypeScript, Vite 8, D3.js, Lucide React |
| **Databases** | PostgreSQL 15, Neo4j 5.13 Community (+ APOC), ChromaDB |
| **AI / RAG** | Google Gemini API, OpenAI API, or built-in 384-dim offline deterministic embedder |
| **Infrastructure** | Docker & Docker Compose |

---

## Project Structure

```text
enterprise-brain/
├── backend/
│   ├── alembic/                # Database migrations
│   ├── app/
│   │   ├── api/routes/         # FastAPI routers (/auth, /users, /skills, /departments, /projects, /graph, /documents, /calendar, /agent)
│   │   ├── core/               # Configuration & JWT/password security
│   │   ├── db/                 # PostgreSQL & Neo4j connections
│   │   ├── models/             # SQLAlchemy ORM models
│   │   ├── schemas/            # Pydantic request/response schemas
│   │   ├── services/           # RAG, vector store, embeddings, graph sync, Coordinator Agent, Chat Agent, RBAC guardrail
│   │   └── main.py             # FastAPI app entrypoint
│   ├── data/                   # HR CSV datasets & ChromaDB persistent vector store
│   ├── scripts/                # Seed, IBM HR ingestion, Neo4j sync, document & calendar seed scripts
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/         # GraphView, KnowledgeBaseView, CoordinatorAgentView, TalentFinder, Directories, Chat Widget
│   │   ├── api.ts              # Typed backend API client
│   │   └── App.tsx
│   ├── Dockerfile
│   ├── package.json
│   └── vite.config.ts
├── demo_inputs/                # Sample CSV, ADR, transcript, and HR policy files for upload demos
├── docker-compose.yml
└── .env                        # Local environment configuration (not committed)
```

---

## Prerequisites

- **Docker** and **Docker Compose** (recommended for full-stack setup)
- *(Optional, for running without Docker)*: **Python 3.11+**, **Node.js 20+**, **PostgreSQL 15**, and **Neo4j 5.13+**

---

## Configuration

Create a `.env` file in the repository root before starting the services:

```env
# PostgreSQL
POSTGRES_USER=enterprise_user
POSTGRES_PASSWORD=enterprise_pass
POSTGRES_DB=enterprise_brain
POSTGRES_HOST=postgres
POSTGRES_PORT=5432
DATABASE_URL=postgresql://enterprise_user:enterprise_pass@postgres:5432/enterprise_brain

# Neo4j
NEO4J_USER=neo4j
NEO4J_PASSWORD=enterprise_neo4j_pass
NEO4J_URI=bolt://neo4j:7687

# JWT Authentication
SECRET_KEY=change-this-to-a-strong-secret-key
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60

# Application
APP_ENV=development
APP_HOST=0.0.0.0
APP_PORT=8000

# Vector Database & RAG Pipeline
VECTOR_STORE_DIR=./data/vector_store
VECTOR_STORE_TYPE=auto
CHUNK_SIZE=500
CHUNK_OVERLAP=60
DEFAULT_TOP_K=5
AUTO_SEED_DOCS=false

# LLM & Embedding Configuration (Optional — falls back to local deterministic embeddings if omitted)
EMBEDDING_PROVIDER=auto
GEMINI_API_KEY=your-gemini-api-key
GEMINI_MODEL=gemini-2.5-flash
GEMINI_CHAT_MODEL=gemini-2.5-flash
GEMINI_EMBEDDING_MODEL=text-embedding-004

# Alternative: OpenAI
# OPENAI_API_KEY=your-openai-api-key
# OPENAI_EMBEDDING_MODEL=text-embedding-3-small
# OPENAI_CHAT_MODEL=gpt-4o-mini
```

> **Note:** If neither `GEMINI_API_KEY` nor `OPENAI_API_KEY` is configured, the RAG pipeline automatically falls back to a built-in deterministic local embedder so semantic search continues to work offline.

---

## Installation & Running (Docker Compose — Recommended)

### 1. Build and start all services

```bash
docker compose up --build -d
```

This starts four containers on `enterprise_network`:
- `enterprise_brain_postgres` — PostgreSQL on host port `5433` (container `5432`)
- `enterprise_brain_neo4j` — Neo4j Browser on `7474` and Bolt on `7687`
- `enterprise_brain_backend` — FastAPI backend on host port `8001` (container `8000`)
- `enterprise_brain_frontend` — React + Vite dev server on host port `3000`

Wait until PostgreSQL and Neo4j pass their health checks (`docker compose ps`). Database tables are created automatically on backend startup (you can also run Alembic migrations via `docker exec -it enterprise_brain_backend alembic upgrade head`).

### 2. Populate sample data

Choose **either** the lightweight synthetic seed **or** the IBM HR Analytics dataset ingestion:

**Option A — Quick synthetic dataset (5 departments, 66 users, 20 skills, 8 projects):**
```bash
docker exec -it enterprise_brain_backend python scripts/seed.py
docker exec -it enterprise_brain_backend python scripts/sync_neo4j.py --clean
```

**Option B — IBM HR Analytics dataset (150 records by default, or pass `--all` for all 1,470 records):**
```bash
docker exec -it enterprise_brain_backend python scripts/ingest_ibm_hr.py --limit 150 --sync-neo4j
```

**Seed sample enterprise documents (Vector DB + RAG) and Coordinator Agent calendar scenario:**
```bash
docker exec -it enterprise_brain_backend python scripts/seed_documents.py
docker exec -it enterprise_brain_backend python scripts/seed_calendar.py
```

### 3. Access the application

| Service | URL |
| --- | --- |
| **Frontend Web App** | http://localhost:3000 |
| **Backend API (Swagger Docs)** | http://localhost:8001/docs |
| **Backend Health Check** | http://localhost:8001/health |
| **Neo4j Browser** | http://localhost:7474 |

To stop all services:
```bash
docker compose down
```

To reset persistent database volumes completely:
```bash
docker compose down -v
```

---

## Running Locally Without Docker

You can run only the databases in Docker (`docker compose up -d postgres neo4j`) and start the backend and frontend natively on your machine.

### 1. Backend

Update `.env` (or export overrides) to point to the host-mapped database ports:
```bash
export DATABASE_URL="postgresql://enterprise_user:enterprise_pass@localhost:5433/enterprise_brain"
export NEO4J_URI="bolt://localhost:7687"
```

Create a virtual environment, install dependencies, and start FastAPI on port `8001` (matching Vite's default proxy target):
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

Run the seeding scripts from the `backend/` directory (with the virtual environment active):
```bash
python scripts/seed.py
python scripts/sync_neo4j.py --clean
python scripts/seed_documents.py
python scripts/seed_calendar.py
```

### 2. Frontend

In a separate terminal:
```bash
cd frontend
npm install
npm run dev
```

The frontend runs at **http://localhost:3000** and proxies `/api` requests to `http://localhost:8001` by default (configurable via `BACKEND_URL`).

---


## API Overview

All REST endpoints are mounted under `/api/v1`:

- `/api/v1/auth` — Login, token validation, current user profile
- `/api/v1/users` — Employee directory, profiles, CSV ingestion
- `/api/v1/departments` — Department CRUD and org structure
- `/api/v1/projects` — Project management and member allocations
- `/api/v1/skills` — Skills catalog and employee skill proficiencies
- `/api/v1/graph` — Neo4j knowledge graph queries, talent finder, and sync endpoints
- `/api/v1/documents` — Document upload/ingestion, semantic search, and RAG Q&A
- `/api/v1/calendar` — Calendar events, Deep Work conflict detection, and Coordinator Agent scheduling/briefings
- `/api/v1/agent` — Omni-agent conversational chat endpoint with RBAC guardrails

Interactive OpenAPI documentation is available at **http://localhost:8001/docs**.
