import os
import json
import math
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from abc import ABC, abstractmethod

try:
    from app.core.config import settings
except Exception:
    settings = None
from app.services.chunking_service import DocumentChunk

# Try importing chromadb safely
try:
    import chromadb
    from chromadb.config import Settings as ChromaSettings
    HAS_CHROMADB = True
except ImportError:
    HAS_CHROMADB = False


@dataclass
class VectorSearchResult:
    chunk_id: str
    document_id: str
    text: str
    score: float
    metadata: Dict[str, Any]


class BaseVectorStore(ABC):
    @abstractmethod
    def upsert_chunks(self, chunks: List[DocumentChunk], embeddings: List[List[float]]) -> int:
        pass

    @abstractmethod
    def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[VectorSearchResult]:
        pass

    @abstractmethod
    def delete_by_document_id(self, document_id: str) -> int:
        pass

    @abstractmethod
    def count(self) -> int:
        pass

    @abstractmethod
    def reset(self) -> None:
        pass


class ChromaVectorStore(BaseVectorStore):
    """
    Vector Store backed by ChromaDB persistent storage.
    """

    COLLECTION_NAME = "enterprise_brain_chunks"

    def __init__(self, persist_dir: str):
        self.persist_dir = persist_dir
        os.makedirs(self.persist_dir, exist_ok=True)
        
        self.client = chromadb.PersistentClient(
            path=self.persist_dir,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self.collection = self.client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    def _sanitize_metadata(self, meta: Dict[str, Any]) -> Dict[str, Any]:
        """ChromaDB metadata values must be str, int, float, or bool."""
        clean = {}
        for k, v in meta.items():
            if v is None:
                continue
            if isinstance(v, (str, int, float, bool)):
                clean[k] = v
            else:
                clean[k] = str(v)
        return clean

    def upsert_chunks(self, chunks: List[DocumentChunk], embeddings: List[List[float]]) -> int:
        if not chunks:
            return 0

        ids = [c.chunk_id for c in chunks]
        texts = [c.text for c in chunks]
        metadatas = [self._sanitize_metadata(c.metadata) for c in chunks]

        self.collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas,
        )
        return len(chunks)

    def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[VectorSearchResult]:
        where_filter = {}
        if filters:
            conditions = []
            for k, v in filters.items():
                if v is not None:
                    conditions.append({k: {"$eq": str(v) if not isinstance(v, (int, float, bool)) else v}})
            
            if len(conditions) == 1:
                where_filter = conditions[0]
            elif len(conditions) > 1:
                where_filter = {"$and": conditions}

        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            where=where_filter if where_filter else None,
            include=["documents", "metadatas", "distances"],
        )

        search_results: List[VectorSearchResult] = []
        if not results or not results["ids"] or not results["ids"][0]:
            return search_results

        ids = results["ids"][0]
        docs = results["documents"][0] if results.get("documents") else [""] * len(ids)
        metas = results["metadatas"][0] if results.get("metadatas") else [{}] * len(ids)
        distances = results["distances"][0] if results.get("distances") else [0.0] * len(ids)

        for chunk_id, doc_text, meta, dist in zip(ids, docs, metas, distances):
            # Cosine distance: similarity = 1 - distance/2
            similarity = max(0.0, min(1.0, 1.0 - (dist / 2.0)))
            doc_id = meta.get("document_id", chunk_id.split("_chunk_")[0])
            search_results.append(
                VectorSearchResult(
                    chunk_id=chunk_id,
                    document_id=doc_id,
                    text=doc_text,
                    score=round(similarity, 4),
                    metadata=meta,
                )
            )

        return search_results

    def delete_by_document_id(self, document_id: str) -> int:
        try:
            items = self.collection.get(where={"document_id": document_id})
            ids_to_del = items.get("ids", [])
            if ids_to_del:
                self.collection.delete(ids=ids_to_del)
                return len(ids_to_del)
        except Exception as e:
            print(f"[ChromaVectorStore] Delete error: {e}")
        return 0

    def count(self) -> int:
        return self.collection.count()

    def reset(self) -> None:
        self.client.delete_collection(self.COLLECTION_NAME)
        self.collection = self.client.get_or_create_collection(
            name=self.COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )


class PersistentJsonVectorStore(BaseVectorStore):
    """
    Self-contained, zero-dependency persistent JSON/SQLite vector store.
    Uses exact cosine similarity ranking and metadata filtering.
    Guarantees seamless operation in environments where ChromaDB binary
    dependencies are not yet built or available.
    """

    def __init__(self, persist_dir: str):
        self.persist_dir = persist_dir
        os.makedirs(self.persist_dir, exist_ok=True)
        self.file_path = os.path.join(self.persist_dir, "vector_index.json")
        self.records: Dict[str, Dict[str, Any]] = {}
        self._load()

    def _load(self):
        if os.path.exists(self.file_path):
            try:
                with open(self.file_path, "r", encoding="utf-8") as f:
                    self.records = json.load(f)
            except Exception as e:
                print(f"[JsonVectorStore] Load warning: {e}. Starting fresh.")
                self.records = {}
        else:
            self.records = {}

    def _save(self):
        tmp_path = self.file_path + ".tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(self.records, f)
        os.replace(tmp_path, self.file_path)

    def _cosine_similarity(self, v1: List[float], v2: List[float]) -> float:
        if not v1 or not v2 or len(v1) != len(v2):
            return 0.0
        dot = sum(a * b for a, b in zip(v1, v2))
        norm1 = math.sqrt(sum(a * a for a in v1))
        norm2 = math.sqrt(sum(b * b for b in v2))
        if norm1 == 0.0 or norm2 == 0.0:
            return 0.0
        sim = dot / (norm1 * norm2)
        # Normalize from [-1, 1] to [0, 1]
        return max(0.0, min(1.0, (sim + 1.0) / 2.0))

    def upsert_chunks(self, chunks: List[DocumentChunk], embeddings: List[List[float]]) -> int:
        for chunk, emb in zip(chunks, embeddings):
            self.records[chunk.chunk_id] = {
                "chunk_id": chunk.chunk_id,
                "document_id": chunk.document_id,
                "text": chunk.text,
                "embedding": emb,
                "metadata": chunk.metadata,
            }
        self._save()
        return len(chunks)

    def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[VectorSearchResult]:
        filters = filters or {}
        scored_items = []

        for chunk_id, record in self.records.items():
            meta = record.get("metadata", {})
            # Check filter criteria
            match = True
            for k, v in filters.items():
                if v is not None and str(meta.get(k)) != str(v):
                    match = False
                    break
            if not match:
                continue

            sim = self._cosine_similarity(query_embedding, record["embedding"])
            scored_items.append(
                VectorSearchResult(
                    chunk_id=chunk_id,
                    document_id=record["document_id"],
                    text=record["text"],
                    score=round(sim, 4),
                    metadata=meta,
                )
            )

        scored_items.sort(key=lambda x: x.score, reverse=True)
        return scored_items[:top_k]

    def delete_by_document_id(self, document_id: str) -> int:
        keys_to_del = [k for k, v in self.records.items() if v.get("document_id") == document_id]
        for k in keys_to_del:
            del self.records[k]
        if keys_to_del:
            self._save()
        return len(keys_to_del)

    def count(self) -> int:
        return len(self.records)

    def reset(self) -> None:
        self.records = {}
        self._save()


# Vector Store Factory
def get_vector_store() -> BaseVectorStore:
    persist_dir = getattr(settings, "VECTOR_STORE_DIR", "./data/vector_store") if settings else "./data/vector_store"
    vtype = getattr(settings, "VECTOR_STORE_TYPE", "auto").lower() if settings else "auto"

    if (vtype in ("auto", "chroma")) and HAS_CHROMADB:
        try:
            return ChromaVectorStore(persist_dir=persist_dir)
        except Exception as e:
            print(f"[VectorStore] ChromaDB initialization failed: {e}. Falling back to PersistentJsonVectorStore.")

    return PersistentJsonVectorStore(persist_dir=persist_dir)


vector_store = get_vector_store()
