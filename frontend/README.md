# Enterprise Brain — Frontend

Web client for **Enterprise Brain**, built with **React 19**, **TypeScript**, **Vite 8**, **D3.js**, and **Lucide React**.

For full-stack architecture, database setup, and Docker instructions, see the root [README.md](../README.md).

## Features & Views

- **Skill & Org Graph (`GraphView`)** — Interactive D3.js force-directed visualization of employees, departments, skills, and projects backed by Neo4j.
- **Knowledge & RAG (`KnowledgeBaseView`)** — Document repository, file upload/ingestion, and semantic RAG search.
- **Coordinator Agent (`CoordinatorAgentView`)** — Calendar timeline, Deep Work focus block conflict resolution, and pre-meeting briefings.
- **Talent Finder (`TalentFinder`)** — Skill-based employee discovery with direct navigation into the knowledge graph.
- **Directories (`EmployeeDirectory`, `ProjectsView`, `DepartmentsView`)** — Browse and manage employees, projects, and departments.
- **Omni-Agent Chat (`FloatingChatWidget`)** — Floating AI assistant available across all tabs with role-aware RBAC responses.
- **Persona Switcher (`LoginModal`)** — Quick login for Admin, Manager, and Employee demo personas.

## Prerequisites

- **Node.js 20+** and **npm**
- Running **Enterprise Brain Backend** API (default: `http://localhost:8001`)

## Install & Run Locally

```bash
cd frontend
npm install
npm run dev
```

The app starts at **http://localhost:3000**.

By default, Vite proxies `/api` requests to `http://localhost:8001` (see `vite.config.ts`). To target a different backend URL, set `BACKEND_URL`:

```bash
BACKEND_URL=http://localhost:8001 npm run dev
```

## Available Scripts

| Command | Description |
| --- | --- |
| `npm run dev` | Start Vite development server on port `3000` |
| `npm run build` | Run TypeScript type-checking (`tsc -b`) and build production bundle to `dist/` |
| `npm run preview` | Preview the production build locally |
| `npm run lint` | Lint source files with Oxlint |
