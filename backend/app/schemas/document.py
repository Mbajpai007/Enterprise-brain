from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from app.models.document import DocumentType


class DocumentBase(BaseModel):
    title: str = Field(..., max_length=255, description="Document title")
    doc_type: DocumentType = Field(default=DocumentType.GENERAL, description="Category of document")
    department_id: Optional[str] = Field(None, description="Associated Department ID")
    project_id: Optional[str] = Field(None, description="Associated Project ID")
    source_uri: Optional[str] = Field(None, description="Original source or file path")
    metadata_json: Optional[str] = Field(None, description="Additional custom metadata as JSON string")
    access_tier: str = Field(default="INTERNAL", description="Access tier: PUBLIC, INTERNAL, RESTRICTED_HR_ONLY")


class DocumentCreate(DocumentBase):
    content: str = Field(..., min_length=10, description="Full text content of the document")
    author_id: Optional[str] = Field(None, description="Author / User ID")


class DocumentRead(DocumentBase):
    id: str
    chunk_count: int
    author_id: Optional[str] = None
    author_name: Optional[str] = None
    department_name: Optional[str] = None
    project_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DocumentChunkRead(BaseModel):
    chunk_id: str
    document_id: str
    chunk_index: int
    total_chunks: int
    text: str
    start_char: int
    end_char: int
    metadata: Dict[str, Any] = Field(default_factory=dict)


class DocumentDetail(DocumentRead):
    content: str
    chunks: List[DocumentChunkRead] = Field(default_factory=list)


# Search & RAG Schemas
class SemanticSearchRequest(BaseModel):
    query: str = Field(..., min_length=2, description="Natural language search query")
    top_k: int = Field(5, ge=1, le=20, description="Number of results to retrieve")
    department_id: Optional[str] = Field(None, description="Optional department filter")
    project_id: Optional[str] = Field(None, description="Optional project filter")
    doc_type: Optional[DocumentType] = Field(None, description="Optional document type filter")
    min_score: float = Field(0.0, ge=0.0, le=1.0, description="Minimum similarity score threshold")


class SemanticSearchResult(BaseModel):
    chunk_id: str
    document_id: str
    document_title: str
    doc_type: DocumentType
    text: str
    score: float = Field(..., description="Cosine similarity score (0.0 to 1.0)")
    chunk_index: int
    total_chunks: int
    department_id: Optional[str] = None
    department_name: Optional[str] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    author_name: Optional[str] = None


class RAGQueryRequest(BaseModel):
    query: str = Field(..., min_length=3, description="Question or task prompt for the AI Brain")
    top_k: int = Field(4, ge=1, le=10, description="Number of relevant document chunks to inject as context")
    department_id: Optional[str] = Field(None, description="Optional department filter")
    project_id: Optional[str] = Field(None, description="Optional project filter")
    doc_type: Optional[DocumentType] = Field(None, description="Optional document type filter")


class RAGResponse(BaseModel):
    query: str
    answer: str
    sources: List[SemanticSearchResult] = Field(default_factory=list)
    confidence: float = Field(..., ge=0.0, le=1.0, description="Estimated confidence score based on context grounding")
    model: str
    context_chunks_used: int
    execution_time_ms: float


class VectorStatsResponse(BaseModel):
    total_documents: int
    total_chunks: int
    vector_store_type: str
    embedding_provider: str
    embedding_dimension: int
    storage_path: str
