from pydantic import BaseModel
from typing import List, Dict, Any, Optional


class GraphNode(BaseModel):
    id: str
    name: str
    type: str  # "User", "Skill", "Department", "Project"
    group: str
    properties: Dict[str, Any] = {}


class GraphLink(BaseModel):
    source: str
    target: str
    type: str  # "HAS_SKILL", "BELONGS_TO", "REPORTS_TO", "ASSIGNED_TO", "MANAGED_BY"
    properties: Dict[str, Any] = {}


class GraphDataResponse(BaseModel):
    nodes: List[GraphNode]
    links: List[GraphLink]
    total_nodes: int
    total_links: int
