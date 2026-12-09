from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Form, status
from sqlalchemy.orm import Session
from sqlalchemy import or_
from typing import Optional, List
import io
import os
import re
import uuid
import zipfile
import xml.etree.ElementTree as ET

from app.api.deps import get_db, get_current_user, get_optional_user
from app.models.user import User
from app.models.document import Document, DocumentType
from app.models.department import Department
from app.models.project import Project
from app.schemas.document import (
    DocumentCreate,
    DocumentRead,
    DocumentDetail,
    DocumentChunkRead,
    SemanticSearchRequest,
    SemanticSearchResult,
    RAGQueryRequest,
    RAGResponse,
    VectorStatsResponse,
)
from app.services.rag_service import rag_service
from app.core.config import settings

router = APIRouter(prefix="/documents", tags=["Documents & RAG"])


@router.get("", response_model=List[DocumentRead])
def list_documents(
    doc_type: Optional[DocumentType] = Query(None, description="Filter by document type"),
    department_id: Optional[str] = Query(None, description="Filter by department"),
    project_id: Optional[str] = Query(None, description="Filter by project"),
    q: Optional[str] = Query(None, description="Search keyword in title"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    query = db.query(Document)

    if doc_type:
        query = query.filter(Document.doc_type == doc_type)
    if department_id:
        query = query.filter(Document.department_id == department_id)
    if project_id:
        query = query.filter(Document.project_id == project_id)
    if q:
        query = query.filter(Document.title.ilike(f"%{q}%"))

    docs = query.order_by(Document.created_at.desc()).offset(offset).limit(limit).all()

    # Pre-fetch department, project, and author names
    dept_ids = [d.department_id for d in docs if d.department_id]
    proj_ids = [d.project_id for d in docs if d.project_id]
    user_ids = [d.author_id for d in docs if d.author_id]

    depts = {d.id: d.name for d in db.query(Department).filter(Department.id.in_(dept_ids)).all()} if dept_ids else {}
    projs = {p.id: p.name for p in db.query(Project).filter(Project.id.in_(proj_ids)).all()} if proj_ids else {}
    users = {u.id: u.name for u in db.query(User).filter(User.id.in_(user_ids)).all()} if user_ids else {}

    results = []
    for d in docs:
        results.append(
            DocumentRead(
                id=d.id,
                title=d.title,
                doc_type=d.doc_type,
                department_id=d.department_id,
                project_id=d.project_id,
                author_id=d.author_id,
                chunk_count=d.chunk_count,
                source_uri=d.source_uri,
                metadata_json=d.metadata_json,
                access_tier=getattr(d, "access_tier", "INTERNAL"),
                created_at=d.created_at,
                updated_at=d.updated_at,
                department_name=depts.get(d.department_id),
                project_name=projs.get(d.project_id),
                author_name=users.get(d.author_id),
            )
        )
    return results


def _extract_text_from_upload(filename: str, raw_bytes: bytes) -> str:
    ext = os.path.splitext(filename or "")[1].lower()
    if ext == ".docx":
        try:
            with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
                xml_content = zf.read("word/document.xml")
            root = ET.fromstring(xml_content)
            paragraphs = []
            for p in root.iter():
                if p.tag.endswith("}p") or p.tag == "p":
                    texts = [t.text for t in p.iter() if (t.tag.endswith("}t") or t.tag == "t") and t.text]
                    if texts:
                        paragraphs.append("".join(texts))
            return "\n".join(paragraphs).strip()
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Could not extract text from DOCX file: {e}")

    if ext == ".pdf":
        for mod_name in ("pypdf", "PyPDF2"):
            try:
                mod = __import__(mod_name)
                reader = mod.PdfReader(io.BytesIO(raw_bytes))
                text = "\n".join((page.extract_text() or "") for page in reader.pages).strip()
                if text:
                    return text
            except Exception:
                pass
        decoded = raw_bytes.decode("latin-1", errors="ignore")
        matches = re.findall(r"\(([^()]{3,})\)", decoded)
        cleaned = " ".join(m for m in matches if any(c.isalpha() for c in m)).strip()
        if len(cleaned) >= 20:
            return cleaned
        raise HTTPException(
            status_code=400,
            detail="PDF text extraction requires uncompressed text or a .md, .txt, .docx, .csv, or .json file.",
        )

    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return raw_bytes.decode(enc).strip()
        except UnicodeDecodeError:
            continue
    raise HTTPException(status_code=400, detail="Unsupported file encoding. Please upload UTF-8 text, Markdown, DOCX, CSV, or JSON.")


def _persist_and_vectorize_document(
    db: Session,
    title: str,
    content: str,
    doc_type: DocumentType,
    department_id: Optional[str],
    project_id: Optional[str],
    author_id: Optional[str],
    source_uri: Optional[str] = None,
    metadata_json: Optional[str] = None,
    access_tier: str = "INTERNAL",
) -> DocumentRead:
    clean_dept_id = department_id.strip() if isinstance(department_id, str) and department_id.strip() else None
    clean_proj_id = project_id.strip() if isinstance(project_id, str) and project_id.strip() else None
    clean_tier = access_tier if access_tier in ("PUBLIC", "INTERNAL", "RESTRICTED_HR_ONLY") else "INTERNAL"

    if clean_dept_id and not db.query(Department.id).filter(Department.id == clean_dept_id).first():
        clean_dept_id = None
    if clean_proj_id and not db.query(Project.id).filter(Project.id == clean_proj_id).first():
        clean_proj_id = None

    doc_id = str(uuid.uuid4())

    # Ingest into Vector Store
    chunks = rag_service.ingest_document(
        document_id=doc_id,
        title=title,
        content=content,
        doc_type=doc_type.value,
        department_id=clean_dept_id,
        project_id=clean_proj_id,
        author_id=author_id,
        extra_metadata={"access_tier": clean_tier},
    )

    # Persist in Relational DB
    doc = Document(
        id=doc_id,
        title=title,
        content=content,
        doc_type=doc_type,
        department_id=clean_dept_id,
        project_id=clean_proj_id,
        author_id=author_id,
        chunk_count=len(chunks),
        source_uri=source_uri,
        metadata_json=metadata_json,
        access_tier=clean_tier,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    dept_name = db.query(Department.name).filter(Department.id == doc.department_id).scalar() if doc.department_id else None
    proj_name = db.query(Project.name).filter(Project.id == doc.project_id).scalar() if doc.project_id else None
    author_name = db.query(User.name).filter(User.id == doc.author_id).scalar() if doc.author_id else None

    return DocumentRead(
        id=doc.id,
        title=doc.title,
        doc_type=doc.doc_type,
        department_id=doc.department_id,
        project_id=doc.project_id,
        author_id=doc.author_id,
        chunk_count=doc.chunk_count,
        source_uri=doc.source_uri,
        metadata_json=doc.metadata_json,
        access_tier=doc.access_tier,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
        department_name=dept_name,
        project_name=proj_name,
        author_name=author_name,
    )


@router.post("", response_model=DocumentRead, status_code=status.HTTP_201_CREATED)
def create_document(
    doc_in: DocumentCreate,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    author_id = doc_in.author_id or (current_user.id if current_user else None)
    return _persist_and_vectorize_document(
        db=db,
        title=doc_in.title.strip(),
        content=doc_in.content.strip(),
        doc_type=doc_in.doc_type,
        department_id=doc_in.department_id,
        project_id=doc_in.project_id,
        author_id=author_id,
        source_uri=doc_in.source_uri,
        metadata_json=doc_in.metadata_json,
        access_tier=doc_in.access_tier,
    )


@router.post("/upload", response_model=DocumentRead, status_code=status.HTTP_201_CREATED)
async def upload_document_file(
    file: UploadFile = File(...),
    title: Optional[str] = Form(None),
    doc_type: DocumentType = Form(DocumentType.GENERAL),
    department_id: Optional[str] = Form(None),
    project_id: Optional[str] = Form(None),
    access_tier: str = Form("INTERNAL"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """
    Upload a document file (.md, .txt, .docx, .csv, .json, .pdf), extract its text,
    chunk and vectorize into the Vector Store, and persist metadata in PostgreSQL.
    """
    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    content = _extract_text_from_upload(file.filename or "uploaded.txt", raw_bytes)
    if len(content) < 10:
        raise HTTPException(
            status_code=400,
            detail="Extracted document text must be at least 10 characters long.",
        )

    final_title = (title or "").strip()
    if not final_title:
        base_name = os.path.splitext(file.filename or "Uploaded Document")[0]
        final_title = base_name.replace("_", " ").replace("-", " ").strip() or "Uploaded Document"

    author_id = current_user.id if current_user else None
    return _persist_and_vectorize_document(
        db=db,
        title=final_title,
        content=content,
        doc_type=doc_type,
        department_id=department_id,
        project_id=project_id,
        author_id=author_id,
        source_uri=f"upload://{file.filename}",
        access_tier=access_tier,
    )


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    dept_name = db.query(Department.name).filter(Department.id == doc.department_id).scalar() if doc.department_id else None
    proj_name = db.query(Project.name).filter(Project.id == doc.project_id).scalar() if doc.project_id else None
    author_name = db.query(User.name).filter(User.id == doc.author_id).scalar() if doc.author_id else None

    # Re-chunk on demand for chunk visualization
    chunks = rag_service.chunker.chunk_document(document_id=doc.id, content=doc.content)
    chunk_reads = [
        DocumentChunkRead(
            chunk_id=c.chunk_id,
            document_id=c.document_id,
            chunk_index=c.chunk_index,
            total_chunks=c.total_chunks,
            text=c.text,
            start_char=c.start_char,
            end_char=c.end_char,
            metadata=c.metadata,
        )
        for c in chunks
    ]

    return DocumentDetail(
        id=doc.id,
        title=doc.title,
        doc_type=doc.doc_type,
        department_id=doc.department_id,
        project_id=doc.project_id,
        author_id=doc.author_id,
        chunk_count=doc.chunk_count,
        source_uri=doc.source_uri,
        metadata_json=doc.metadata_json,
        access_tier=getattr(doc, "access_tier", "INTERNAL"),
        created_at=doc.created_at,
        updated_at=doc.updated_at,
        department_name=dept_name,
        project_name=proj_name,
        author_name=author_name,
        content=doc.content,
        chunks=chunk_reads,
    )


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    # Remove from Vector DB
    rag_service.remove_document(document_id)

    # Remove from PostgreSQL
    db.delete(doc)
    db.commit()
    return None


@router.post("/search", response_model=List[SemanticSearchResult])
def semantic_search(
    body: SemanticSearchRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """
    Search vector database using semantic similarity.
    """
    return rag_service.semantic_search(
        query=body.query,
        db=db,
        top_k=body.top_k,
        department_id=body.department_id,
        project_id=body.project_id,
        doc_type=body.doc_type,
        min_score=body.min_score,
        current_user=current_user,
    )


@router.post("/rag", response_model=RAGResponse)
def execute_rag(
    body: RAGQueryRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """
    Retrieval-Augmented Generation (RAG):
    Retrieves most relevant document chunks and synthesizes an answer with citations.
    """
    return rag_service.answer_query(
        query=body.query,
        db=db,
        top_k=body.top_k,
        department_id=body.department_id,
        project_id=body.project_id,
        doc_type=body.doc_type,
        current_user=current_user,
    )


@router.get("/stats/summary", response_model=VectorStatsResponse)
def get_vector_stats(
    db: Session = Depends(get_db),
):
    total_docs = db.query(Document).count()
    total_chunks = rag_service.vector_store.count()
    store_name = rag_service.vector_store.__class__.__name__

    return VectorStatsResponse(
        total_documents=total_docs,
        total_chunks=total_chunks,
        vector_store_type=store_name,
        embedding_provider=rag_service.embedder.provider,
        embedding_dimension=rag_service.embedder.dimension,
        storage_path=settings.VECTOR_STORE_DIR,
    )


@router.post("/seed/sample-data")
def seed_sample_documents_endpoint(
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_optional_user),
):
    """
    Seeds a suite of realistic enterprise documents (ADRs, meeting transcripts, HR policies, PRDs)
    and indexes them in both Postgres and the Vector Store.
    """
    from scripts.seed_documents import create_sample_documents
    seeded = create_sample_documents(db=db)
    return {
        "status": "success",
        "message": f"Successfully seeded and vectorized {len(seeded)} enterprise documents.",
        "documents": [{"id": d.id, "title": d.title, "chunks": d.chunk_count} for d in seeded],
    }
