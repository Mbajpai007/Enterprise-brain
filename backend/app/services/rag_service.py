import time
import re
from typing import List, Dict, Any, Optional
try:
    from sqlalchemy.orm import Session
except ImportError:
    Session = Any

try:
    import httpx
except ImportError:
    httpx = None

try:
    from app.core.config import settings
except Exception:
    settings = None

from app.services.chunking_service import DocumentChunker, DocumentChunk
from app.services.embedding_service import embedding_service
from app.services.vector_store import vector_store, VectorSearchResult

try:
    from app.schemas.document import (
        SemanticSearchResult,
        RAGResponse,
        DocumentType,
    )
    from app.models.document import Document
    from app.models.department import Department
    from app.models.project import Project
    from app.models.user import User
except Exception:
    SemanticSearchResult = Any
    RAGResponse = Any
    DocumentType = Any
    Document = Any
    Department = Any
    Project = Any
    User = Any


class RAGService:
    def __init__(self):
        self.chunker = DocumentChunker()
        self.embedder = embedding_service
        self.vector_store = vector_store

    def ingest_document(
        self,
        document_id: str,
        title: str,
        content: str,
        doc_type: str,
        department_id: Optional[str] = None,
        project_id: Optional[str] = None,
        author_id: Optional[str] = None,
        extra_metadata: Optional[Dict[str, Any]] = None,
    ) -> List[DocumentChunk]:
        """
        Chunks the document, computes vector embeddings, and indexes in the vector store.
        """
        metadata = {
            "title": title,
            "doc_type": str(doc_type),
            "department_id": department_id or "",
            "project_id": project_id or "",
            "author_id": author_id or "",
        }
        if extra_metadata:
            metadata.update(extra_metadata)

        # 1. Chunking
        chunks = self.chunker.chunk_document(
            document_id=document_id,
            content=content,
            base_metadata=metadata,
        )

        if not chunks:
            return []

        # 2. Embedding
        texts = [c.text for c in chunks]
        embeddings = self.embedder.embed_batch(texts)

        # 3. Vector DB Upsert
        self.vector_store.upsert_chunks(chunks, embeddings)
        return chunks

    def remove_document(self, document_id: str) -> int:
        return self.vector_store.delete_by_document_id(document_id)

    def semantic_search(
        self,
        query: str,
        db: Session,
        top_k: int = 5,
        department_id: Optional[str] = None,
        project_id: Optional[str] = None,
        doc_type: Optional[DocumentType] = None,
        min_score: float = 0.0,
        current_user: Optional[Any] = None,
    ) -> List[SemanticSearchResult]:
        """
        Vector similarity search over all indexed enterprise chunks,
        enriched with relational data from PostgreSQL and filtered by RBAC guardrails.
        """
        query_emb = self.embedder.embed_text(query)

        filters = {}
        if department_id:
            filters["department_id"] = department_id
        if project_id:
            filters["project_id"] = project_id
        if doc_type:
            filters["doc_type"] = doc_type.value if hasattr(doc_type, "value") else str(doc_type)

        raw_results = self.vector_store.search(
            query_embedding=query_emb,
            top_k=top_k * 2,  # Fetch slightly more to filter min_score & deduplicate
            filters=filters if filters else None,
        )

        # Cache relational lookups to avoid N+1 queries
        doc_ids = list(set(r.document_id for r in raw_results))
        documents = {d.id: d for d in db.query(Document).filter(Document.id.in_(doc_ids)).all()} if doc_ids else {}
        
        dept_ids = list(set(d.department_id for d in documents.values() if d.department_id))
        depts = {d.id: d.name for d in db.query(Department).filter(Department.id.in_(dept_ids)).all()} if dept_ids else {}

        proj_ids = list(set(d.project_id for d in documents.values() if d.project_id))
        projs = {p.id: p.name for p in db.query(Project).filter(Project.id.in_(proj_ids)).all()} if proj_ids else {}

        author_ids = list(set(d.author_id for d in documents.values() if d.author_id))
        authors = {u.id: u.name for u in db.query(User).filter(User.id.in_(author_ids)).all()} if author_ids else {}

        results: List[SemanticSearchResult] = []
        for r in raw_results:
            if r.score < min_score:
                continue

            doc = documents.get(r.document_id)

            # RBAC Privacy Guardrail Check (Thesis Challenge #2)
            # Restricted HR documents containing compensation/flight risks are withheld from non-admins
            doc_access_tier = getattr(doc, "access_tier", None) if doc else r.metadata.get("access_tier", "INTERNAL")
            if doc_access_tier == "RESTRICTED_HR_ONLY":
                user_role = getattr(current_user, "role", None)
                role_val = user_role.value if hasattr(user_role, "value") else str(user_role or "")
                if role_val != "ADMIN":
                    continue  # Suppressed by RBAC guardrail!
            title = doc.title if doc else r.metadata.get("title", "Untitled Document")
            dtype_val = doc.doc_type if doc else r.metadata.get("doc_type", DocumentType.GENERAL)
            if isinstance(dtype_val, str):
                try:
                    dtype_val = DocumentType(dtype_val)
                except ValueError:
                    dtype_val = DocumentType.GENERAL

            dept_name = depts.get(doc.department_id) if doc and doc.department_id else None
            proj_name = projs.get(doc.project_id) if doc and doc.project_id else None
            author_name = authors.get(doc.author_id) if doc and doc.author_id else None

            results.append(
                SemanticSearchResult(
                    chunk_id=r.chunk_id,
                    document_id=r.document_id,
                    document_title=title,
                    doc_type=dtype_val,
                    text=r.text,
                    score=r.score,
                    chunk_index=int(r.metadata.get("chunk_index", 0)),
                    total_chunks=int(r.metadata.get("total_chunks", 1)),
                    department_id=doc.department_id if doc else None,
                    department_name=dept_name,
                    project_id=doc.project_id if doc else None,
                    project_name=proj_name,
                    author_name=author_name,
                )
            )

            if len(results) >= top_k:
                break

        return results

    def answer_query(
        self,
        query: str,
        db: Session,
        top_k: int = 4,
        department_id: Optional[str] = None,
        project_id: Optional[str] = None,
        doc_type: Optional[DocumentType] = None,
        current_user: Optional[Any] = None,
    ) -> RAGResponse:
        """
        Complete Retrieval-Augmented Generation (RAG) execution:
        Retrieves top relevant chunks, grounds the context, and generates
        a synthesized response with source citations.
        """
        start_time = time.time()

        # Step 1: Retrieval (with RBAC filtering)
        sources = self.semantic_search(
            query=query,
            db=db,
            top_k=top_k,
            department_id=department_id,
            project_id=project_id,
            doc_type=doc_type,
            min_score=0.15,
            current_user=current_user,
        )

        if not sources:
            elapsed = (time.time() - start_time) * 1000
            return RAGResponse(
                query=query,
                answer=(
                    "No relevant enterprise documents or meeting transcripts were found matching your query. "
                    "Try broadening your search terms or adjusting the department/project filters."
                ),
                sources=[],
                confidence=0.0,
                model="enterprise-brain-synthesizer",
                context_chunks_used=0,
                execution_time_ms=round(elapsed, 2),
            )

        # Step 2: Context Formatting
        context_blocks = []
        for i, src in enumerate(sources, 1):
            source_header = f"[Source {i}]: {src.document_title} (Type: {src.doc_type.value}"
            if src.project_name:
                source_header += f", Project: {src.project_name}"
            if src.department_name:
                source_header += f", Department: {src.department_name}"
            source_header += f", Chunk {src.chunk_index + 1}/{src.total_chunks})"
            context_blocks.append(f"{source_header}\n{src.text}")

        context_str = "\n\n".join(context_blocks)

        # Step 3: Generation (OpenAI / Gemini / Local Synthesizer)
        answer = None
        model_used = "enterprise-brain-synthesizer"

        if settings.OPENAI_API_KEY:
            try:
                answer = self._generate_openai(query, context_str)
                model_used = settings.OPENAI_CHAT_MODEL
            except Exception as e:
                print(f"[RAGService] OpenAI generation failed: {e}")

        if not answer and settings.GEMINI_API_KEY:
            try:
                answer = self._generate_gemini(query, context_str)
                model_used = settings.GEMINI_CHAT_MODEL
            except Exception as e:
                print(f"[RAGService] Gemini generation failed: {e}")

        if not answer:
            answer = self._synthesize_local(query, sources)
            model_used = "enterprise-brain-synthesizer"

        # Calculate confidence based on top source similarity
        top_score = sources[0].score if sources else 0.0
        confidence = min(0.99, max(0.40, top_score * 0.95 + 0.1))

        elapsed = (time.time() - start_time) * 1000
        return RAGResponse(
            query=query,
            answer=answer,
            sources=sources,
            confidence=round(confidence, 3),
            model=model_used,
            context_chunks_used=len(sources),
            execution_time_ms=round(elapsed, 2),
        )

    def _generate_openai(self, query: str, context: str) -> str:
        prompt = (
            "You are the Enterprise Brain AI Assistant. Use ONLY the provided enterprise context "
            "to answer the question. Cite your sources using [Source N] tags throughout your answer. "
            "If the answer cannot be determined from the context, state that clearly.\n\n"
            f"Context:\n{context}\n\n"
            f"Question: {query}\n"
            "Answer:"
        )
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": settings.OPENAI_CHAT_MODEL,
            "messages": [
                {"role": "system", "content": "You are Enterprise Brain, a knowledgeable enterprise assistant."},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
        }
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"].strip()

    def _generate_gemini(self, query: str, context: str) -> str:
        prompt = (
            "You are the Enterprise Brain AI Assistant. Use ONLY the provided enterprise context "
            "to answer the question. Cite your sources using [Source N] tags throughout your answer. "
            "If the answer cannot be determined from the context, state that clearly.\n\n"
            f"Context:\n{context}\n\n"
            f"Question: {query}"
        )
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_CHAT_MODEL}:generateContent?key={settings.GEMINI_API_KEY}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.2},
        }
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()

    def _synthesize_local(self, query: str, sources: List[SemanticSearchResult]) -> str:
        """
        Extractive and abstractive grounded knowledge synthesizer.
        Extracts salient statements, organizes key takeaways, and cites sources.
        """
        query_words = set(re.findall(r"\b\w{3,}\b", query.lower()))

        findings = []
        for i, src in enumerate(sources, 1):
            # Clean raw markdown heading markers and normalize spaces
            clean_text = re.sub(r"^#+\s*", "", src.text, flags=re.MULTILINE)
            clean_text = re.sub(r"\n#+\s*", " ", clean_text)
            clean_text = re.sub(r"\s+", " ", clean_text).strip()

            sentences = re.split(r"(?<=[.!?])\s+", clean_text)
            scored_sentences = []
            for s in sentences:
                s_strip = s.strip()
                if not s_strip or len(s_strip) < 20:
                    continue
                s_words = set(re.findall(r"\b\w{3,}\b", s_strip.lower()))
                overlap = len(query_words.intersection(s_words))
                scored_sentences.append((overlap, s_strip))

            scored_sentences.sort(key=lambda x: (x[0], len(x[1])), reverse=True)
            top_sentences = [s for _, s in scored_sentences[:2] if s]

            if top_sentences:
                finding_text = " ".join(top_sentences)
                findings.append(f"• **{src.document_title}** [Source {i}]:\n  {finding_text}")

        bullet_points = "\n\n".join(findings)

        primary = sources[0]
        dept_str = f" under {primary.department_name}" if primary.department_name else ""
        proj_str = f" for {primary.project_name}" if primary.project_name else ""

        response = (
            f"Based on internal enterprise documentation (**{primary.document_title}**{dept_str}{proj_str}):\n\n"
            f"### Key Findings & Policies:\n"
            f"{bullet_points}\n\n"
            f"**Summary**: The retrieved documentation outlines the relevant guidelines, compliance requirements, and protocols for this topic [Source 1]."
        )
        return response


# Global singleton instance
rag_service = RAGService()
