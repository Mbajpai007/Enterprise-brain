from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from typing import Dict, Any, List

from app.api.deps import get_db, get_current_user
from app.db.neo4j import get_neo4j_driver
from app.models.user import User
from app.schemas.graph import GraphDataResponse, GraphNode, GraphLink
from app.services.graph_sync import sync_full_postgres_to_neo4j

router = APIRouter(prefix="/graph", tags=["Knowledge Graph"])


@router.get("/stats")
def get_graph_stats(current_user: User = Depends(get_current_user)):
    driver = get_neo4j_driver()
    with driver.session() as session:
        result = session.run(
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
            "users": result["users"] if result else 0,
            "departments": result["depts"] if result else 0,
            "skills": result["skills"] if result else 0,
            "projects": result["projects"] if result else 0,
            "relationships": result["rels"] if result else 0,
        }


@router.post("/sync")
def trigger_graph_sync(
    clean_first: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stats = sync_full_postgres_to_neo4j(db, clean_first=clean_first)
    return {
        "status": "success",
        "message": "Synchronized PostgreSQL records to Neo4j Knowledge Graph.",
        "stats": stats,
    }


@router.get("/overview", response_model=GraphDataResponse)
def get_graph_overview(
    limit_users: int = Query(25, ge=5, le=100, description="Max users to include in overview to keep visual legible"),
    current_user: User = Depends(get_current_user),
):
    driver = get_neo4j_driver()
    with driver.session() as session:
        # Fetch Departments, Skills, Projects, and a subset of Users (including managers)
        cypher = """
        OPTIONAL MATCH (d:Department)
        WITH collect(DISTINCT d) AS depts
        OPTIONAL MATCH (s:Skill)
        WITH depts, collect(DISTINCT s) AS skills
        OPTIONAL MATCH (p:Project)
        WITH depts, skills, collect(DISTINCT p) AS projects
        OPTIONAL MATCH (u:User)
        WITH depts, skills, projects, u ORDER BY u.role DESC LIMIT $limit_users
        WITH depts, skills, projects, collect(u) AS users
        RETURN depts, skills, projects, users;
        """
        record = session.run(cypher, limit_users=limit_users).single()

        node_map: Dict[str, GraphNode] = {}
        links: List[GraphLink] = []

        if record:
            for d in record["depts"]:
                node_map[d["id"]] = GraphNode(
                    id=d["id"],
                    name=d["name"],
                    type="Department",
                    group="department",
                    properties={"description": d.get("description", "")},
                )
            for s in record["skills"]:
                node_map[s["id"]] = GraphNode(
                    id=s["id"],
                    name=s["name"],
                    type="Skill",
                    group="skill",
                    properties={"category": s.get("category", "")},
                )
            for p in record["projects"]:
                node_map[p["id"]] = GraphNode(
                    id=p["id"],
                    name=p["name"],
                    type="Project",
                    group="project",
                    properties={"status": p.get("status", "")},
                )
            for u in record["users"]:
                node_map[u["id"]] = GraphNode(
                    id=u["id"],
                    name=u["name"],
                    type="User",
                    group=u.get("role", "EMPLOYEE").lower(),
                    properties={
                        "email": u.get("email", ""),
                        "role": u.get("role", ""),
                        "job_title": u.get("job_title", ""),
                    },
                )

        user_ids = [k for k, v in node_map.items() if v.type == "User"]
        if user_ids:
            rel_cypher = """
            MATCH (u:User)-[r]->(target)
            WHERE u.id IN $user_ids AND target.id IS NOT NULL
            RETURN u.id AS source, target.id AS target, type(r) AS rel_type, properties(r) AS props;
            """
            rel_records = session.run(rel_cypher, user_ids=user_ids)
            for r in rel_records:
                if r["source"] in node_map and r["target"] in node_map:
                    links.append(
                        GraphLink(
                            source=r["source"],
                            target=r["target"],
                            type=r["rel_type"],
                            properties=dict(r["props"]),
                        )
                    )

        nodes = list(node_map.values())
        return GraphDataResponse(
            nodes=nodes,
            links=links,
            total_nodes=len(nodes),
            total_links=len(links),
        )


@router.get("/user/{user_id}", response_model=GraphDataResponse)
def get_user_subgraph(
    user_id: str,
    current_user: User = Depends(get_current_user),
):
    driver = get_neo4j_driver()
    with driver.session() as session:
        cypher = """
        MATCH (u:User {id: $user_id})
        OPTIONAL MATCH (u)-[r1:BELONGS_TO]->(d:Department)
        OPTIONAL MATCH (u)-[r2:REPORTS_TO]->(m:User)
        OPTIONAL MATCH (direct:User)-[r3:REPORTS_TO]->(u)
        OPTIONAL MATCH (u)-[r4:HAS_SKILL]->(s:Skill)
        OPTIONAL MATCH (u)-[r5:ASSIGNED_TO]->(p:Project)
        RETURN u, d, m, collect(DISTINCT direct) AS directs,
               collect(DISTINCT s) AS skills,
               collect(DISTINCT p) AS projects;
        """
        record = session.run(cypher, user_id=user_id).single()
        if not record or not record["u"]:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found in graph",
            )

        u = record["u"]
        node_map: Dict[str, GraphNode] = {}
        links: List[GraphLink] = []

        # Center User
        node_map[u["id"]] = GraphNode(
            id=u["id"],
            name=u["name"],
            type="User",
            group="focus",
            properties={
                "email": u.get("email", ""),
                "role": u.get("role", ""),
                "job_title": u.get("job_title", ""),
            },
        )

        # Department
        if record["d"]:
            d = record["d"]
            node_map[d["id"]] = GraphNode(
                id=d["id"],
                name=d["name"],
                type="Department",
                group="department",
                properties={"description": d.get("description", "")},
            )
            links.append(GraphLink(source=u["id"], target=d["id"], type="BELONGS_TO"))

        # Manager
        if record["m"]:
            m = record["m"]
            node_map[m["id"]] = GraphNode(
                id=m["id"],
                name=m["name"],
                type="User",
                group="manager",
                properties={"email": m.get("email", ""), "job_title": m.get("job_title", "")},
            )
            links.append(GraphLink(source=u["id"], target=m["id"], type="REPORTS_TO"))

        # Direct reports
        for direct in record["directs"]:
            if direct and direct.get("id"):
                node_map[direct["id"]] = GraphNode(
                    id=direct["id"],
                    name=direct["name"],
                    type="User",
                    group="employee",
                    properties={"job_title": direct.get("job_title", "")},
                )
                links.append(GraphLink(source=direct["id"], target=u["id"], type="REPORTS_TO"))

        # Skills
        for s in record["skills"]:
            if s and s.get("id"):
                node_map[s["id"]] = GraphNode(
                    id=s["id"],
                    name=s["name"],
                    type="Skill",
                    group="skill",
                    properties={"category": s.get("category", "")},
                )
                links.append(GraphLink(source=u["id"], target=s["id"], type="HAS_SKILL"))

        # Projects
        for p in record["projects"]:
            if p and p.get("id"):
                node_map[p["id"]] = GraphNode(
                    id=p["id"],
                    name=p["name"],
                    type="Project",
                    group="project",
                    properties={"status": p.get("status", "")},
                )
                links.append(GraphLink(source=u["id"], target=p["id"], type="ASSIGNED_TO"))

        nodes = list(node_map.values())
        return GraphDataResponse(
            nodes=nodes,
            links=links,
            total_nodes=len(nodes),
            total_links=len(links),
        )


@router.get("/skill/{skill_id}", response_model=GraphDataResponse)
def get_skill_subgraph(
    skill_id: str,
    current_user: User = Depends(get_current_user),
):
    driver = get_neo4j_driver()
    with driver.session() as session:
        cypher = """
        MATCH (s:Skill {id: $skill_id})
        OPTIONAL MATCH (u:User)-[r:HAS_SKILL]->(s)
        RETURN s, collect(DISTINCT u) AS users, collect(DISTINCT r) AS rels;
        """
        record = session.run(cypher, skill_id=skill_id).single()
        if not record or not record["s"]:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Skill not found in graph",
            )

        s = record["s"]
        node_map: Dict[str, GraphNode] = {
            s["id"]: GraphNode(
                id=s["id"],
                name=s["name"],
                type="Skill",
                group="focus",
                properties={"category": s.get("category", "")},
            )
        }
        links: List[GraphLink] = []

        for u in record["users"]:
            if u and u.get("id"):
                node_map[u["id"]] = GraphNode(
                    id=u["id"],
                    name=u["name"],
                    type="User",
                    group=u.get("role", "EMPLOYEE").lower(),
                    properties={
                        "job_title": u.get("job_title", ""),
                        "email": u.get("email", ""),
                    },
                )

        rel_cypher = """
        MATCH (u:User)-[r:HAS_SKILL]->(s:Skill {id: $skill_id})
        RETURN u.id AS source, s.id AS target, properties(r) AS props;
        """
        for r in session.run(rel_cypher, skill_id=skill_id):
            links.append(
                GraphLink(
                    source=r["source"],
                    target=r["target"],
                    type="HAS_SKILL",
                    properties=dict(r["props"]),
                )
            )

        nodes = list(node_map.values())
        return GraphDataResponse(
            nodes=nodes,
            links=links,
            total_nodes=len(nodes),
            total_links=len(links),
        )
