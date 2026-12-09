# Architecture Decision Record (ADR-050)
## Title: Tri-Database Architecture for Enterprise Brain Knowledge Core
**Status**: Accepted
**Deciders**: Manjari Bajpai (Lead AI Architect), Alex Rivera (Engineering Manager), Sarah Chen (Director of Product)
**Date**: 2026-11-18

### Context & Problem Statement
Large organizations struggle with severe knowledge fragmentation across disconnected systems. Transactional employee profiles and RBAC credentials live in relational tables, organizational hierarchies and skill proficiencies form a multi-hop graph, and architecture decisions, meeting transcripts, and HR policies exist as unstructured documents. Relying on a single database engine causes either expensive recursive SQL joins or poor semantic retrieval.

### Decision
Project Apollo adopts a **Tri-Database Architecture** uniting three specialized storage engines:
1. **Relational Database (PostgreSQL)**: System of record for employees, departments, projects, calendar events, JWT authentication, role-based access control (RBAC), and immutable security audit logs.
2. **Knowledge Graph (Neo4j)**: Models organizational relationships such as `(User)-[:BELONGS_TO]->(Department)`, `(User)-[:REPORTS_TO]->(User)`, `(User)-[:HAS_SKILL]->(Skill)`, and `(User)-[:ASSIGNED_TO]->(Project)`. Enables sub-10ms skill discovery and Graph-Master priority verification for the Coordinator Agent.
3. **Vector Database (ChromaDB / Persistent Vector Store)**: Stores 384-dimensional normalized dense embeddings of chunked enterprise documents for cosine-similarity semantic search and Retrieval-Augmented Generation (RAG).

### Chunking, Retrieval & Governance Strategy
- Documents are recursively split into **500-character chunks with 60-character overlap** along heading, paragraph, and sentence boundaries.
- Every vector chunk carries `department_id`, `project_id`, `doc_type`, and `access_tier` metadata tags.
- Under Security Standard **SEC-STD-409**, chunks tagged `RESTRICTED_HR_ONLY` are pre-filtered out before ranking whenever the authenticated user is not an `ADMIN`.

### Consequences & Benefits
- Instant traversal of talent networks and reporting hierarchies without recursive SQL joins.
- Grounded, citation-backed RAG answers across uploaded ADRs, PRDs, and sprint transcripts within 250ms.
- Live ingestion directly from the frontend UI automatically synchronizes PostgreSQL, Neo4j, and the Vector Store.
