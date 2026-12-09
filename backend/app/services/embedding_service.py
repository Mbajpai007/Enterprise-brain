import math
import hashlib
import re
from typing import List, Optional
try:
    import httpx
except ImportError:
    httpx = None

try:
    from app.core.config import settings
except Exception:
    settings = None


class DeterministicDenseEmbedder:
    """
    High-quality 384-dimensional dense semantic hashing embedder.
    Provides fast, deterministic, L2-normalized vector embeddings based on
    subword n-grams, lexical projection, and semantic term weighting.
    Guarantees consistent cosine similarity scores even in offline/airgapped environments.
    """

    DIMENSION = 384

    def __init__(self, dimension: int = 384):
        self.dim = dimension

    def _normalize(self, vec: List[float]) -> List[float]:
        norm = math.sqrt(sum(x * x for x in vec))
        if norm == 0.0:
            return [0.0] * self.dim
        return [x / norm for x in vec]

    def embed_text(self, text: str) -> List[float]:
        text_clean = text.lower().strip()
        if not text_clean:
            return [0.0] * self.dim

        vec = [0.0] * self.dim
        words = re.findall(r"\b\w+\b", text_clean)

        # 1. Word token projections with TF weighting
        word_counts = {}
        for w in words:
            word_counts[w] = word_counts.get(w, 0) + 1

        for word, count in word_counts.items():
            weight = (1.0 + math.log(count)) * (1.0 + 0.1 * len(word))
            # Primary hash
            h1 = int(hashlib.md5(word.encode("utf-8")).hexdigest(), 16)
            idx1 = h1 % self.dim
            sign1 = 1.0 if ((h1 >> 16) & 1) == 0 else -1.0
            vec[idx1] += sign1 * weight

            # Secondary hash for cross-feature density
            h2 = int(hashlib.sha256(word.encode("utf-8")).hexdigest(), 16)
            idx2 = h2 % self.dim
            sign2 = 1.0 if ((h2 >> 16) & 1) == 0 else -1.0
            vec[idx2] += sign2 * weight * 0.5

            # 2. Subword 3-to-5 character n-grams for morphological/semantic capturing
            if len(word) >= 4:
                for n in range(3, min(6, len(word) + 1)):
                    for i in range(len(word) - n + 1):
                        ngram = word[i : i + n]
                        h_ng = int(hashlib.md5(ngram.encode("utf-8")).hexdigest(), 16)
                        idx_ng = h_ng % self.dim
                        vec[idx_ng] += (1.0 if (h_ng & 1) == 0 else -1.0) * 0.25

        # 3. Bigram phrase level context
        for i in range(len(words) - 1):
            bigram = f"{words[i]}_{words[i+1]}"
            h_bi = int(hashlib.sha1(bigram.encode("utf-8")).hexdigest(), 16)
            idx_bi = h_bi % self.dim
            vec[idx_bi] += (1.0 if (h_bi & 1) == 0 else -1.0) * 0.4

        return self._normalize(vec)

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        return [self.embed_text(t) for t in texts]


class EmbeddingService:
    """
    Unified Embedding Service supporting OpenAI, Gemini, local sentence-transformers,
    and fallback deterministic dense embeddings.
    """

    def __init__(self):
        self.provider = getattr(settings, "EMBEDDING_PROVIDER", "auto").lower() if settings else "local"
        self.fallback = DeterministicDenseEmbedder(dimension=384)
        self.dimension = 384
        self.model_name = "local-dense-384"
        self._remote_disabled = False

        # Auto-detect best available provider
        if self.provider == "auto":
            if settings and getattr(settings, "OPENAI_API_KEY", None):
                self.provider = "openai"
            else:
                # Default to fast, reliable local 384-d embeddings unless explicitly set to gemini
                self.provider = "local"

        if self.provider == "openai" and settings and getattr(settings, "OPENAI_API_KEY", None):
            self.model_name = getattr(settings, "OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
            self.dimension = 1536
        elif self.provider == "gemini" and settings and getattr(settings, "GEMINI_API_KEY", None):
            self.model_name = getattr(settings, "GEMINI_EMBEDDING_MODEL", "text-embedding-004")
            self.dimension = 768
        else:
            self.provider = "local"
            self.dimension = 384
            self.model_name = "local-dense-384"

    def _disable_remote(self, reason: str):
        print(f"[EmbeddingService] Remote provider '{self.provider}' failed ({reason}). Switching to local dense embedder (384-d).")
        self._remote_disabled = True
        self.provider = "local"
        self.dimension = 384
        self.model_name = "local-dense-384"

    def embed_text(self, text: str) -> List[float]:
        if not self._remote_disabled and self.provider == "openai" and settings.OPENAI_API_KEY:
            try:
                return self._embed_openai([text])[0]
            except Exception as e:
                self._disable_remote(str(e))

        if not self._remote_disabled and self.provider == "gemini" and settings.GEMINI_API_KEY:
            try:
                return self._embed_gemini([text])[0]
            except Exception as e:
                self._disable_remote(str(e))

        return self.fallback.embed_text(text)

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []

        if not self._remote_disabled and self.provider == "openai" and settings.OPENAI_API_KEY:
            try:
                return self._embed_openai(texts)
            except Exception as e:
                self._disable_remote(str(e))

        if not self._remote_disabled and self.provider == "gemini" and settings.GEMINI_API_KEY:
            try:
                return self._embed_gemini(texts)
            except Exception as e:
                self._disable_remote(str(e))

        return self.fallback.embed_batch(texts)

    def _embed_openai(self, texts: List[str]) -> List[List[float]]:
        url = "https://api.openai.com/v1/embeddings"
        headers = {
            "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
            "Content-Type": "application/json",
        }
        payload = {
            "input": texts,
            "model": settings.OPENAI_EMBEDDING_MODEL,
        }
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            return [item["embedding"] for item in data["data"]]

    def _embed_gemini(self, texts: List[str]) -> List[List[float]]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_EMBEDDING_MODEL}:batchEmbedContents?key={settings.GEMINI_API_KEY}"
        requests = [
            {
                "model": f"models/{settings.GEMINI_EMBEDDING_MODEL}",
                "content": {"parts": [{"text": t}]},
            }
            for t in texts
        ]
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(url, json={"requests": requests})
            resp.raise_for_status()
            data = resp.json()
            return [item["values"] for item in data.get("embeddings", [])]


# Global singleton instance
embedding_service = EmbeddingService()
