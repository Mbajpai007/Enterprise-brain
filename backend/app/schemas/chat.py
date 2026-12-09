from pydantic import BaseModel, Field
from typing import Optional, List, Any
from datetime import datetime


class ChatMessage(BaseModel):
    role: str = Field(..., description="'user', 'assistant', or 'system'")
    content: str = Field(..., description="Message text")
    timestamp: Optional[datetime] = None


class ChatSource(BaseModel):
    title: str
    source_type: str  # "vector_rag", "knowledge_graph", "sql_database", "coordinator_agent"
    snippet: Optional[str] = None
    url_or_tab: Optional[str] = None  # e.g. "knowledge", "graph", "coordinator", "employees", "projects"
    score: Optional[float] = None


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    history: Optional[List[ChatMessage]] = Field(default_factory=list)
    user_id: Optional[str] = None


class ChatResponse(BaseModel):
    response: str
    agent_mode: str  # "KNOWLEDGE_RAG", "KNOWLEDGE_GRAPH", "COORDINATOR_CALENDAR", "HYBRID_SYNTHESIS", "ENTERPRISE_NAVIGATOR"
    sources: List[ChatSource] = Field(default_factory=list)
    suggested_actions: List[str] = Field(default_factory=list)
    active_tab_suggestion: Optional[str] = None
