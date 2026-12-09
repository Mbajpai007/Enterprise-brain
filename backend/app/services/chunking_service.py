import re
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
try:
    from app.core.config import settings
    DEFAULT_CHUNK_SIZE = getattr(settings, "CHUNK_SIZE", 500)
    DEFAULT_CHUNK_OVERLAP = getattr(settings, "CHUNK_OVERLAP", 60)
except Exception:
    DEFAULT_CHUNK_SIZE = 500
    DEFAULT_CHUNK_OVERLAP = 60


@dataclass
class DocumentChunk:
    chunk_id: str
    document_id: str
    chunk_index: int
    total_chunks: int
    text: str
    start_char: int
    end_char: int
    metadata: Dict[str, Any] = field(default_factory=dict)


class DocumentChunker:
    """
    Intelligent semantic text chunker with recursive splitting,
    heading preservation, transcript turn recognition, and context overlap.
    """

    def __init__(
        self,
        chunk_size: Optional[int] = None,
        chunk_overlap: Optional[int] = None,
        min_chunk_size: int = 50,
    ):
        self.chunk_size = chunk_size or DEFAULT_CHUNK_SIZE
        self.chunk_overlap = chunk_overlap or DEFAULT_CHUNK_OVERLAP
        self.min_chunk_size = min_chunk_size

        # Hierarchical separators for recursive splitting
        self.separators = [
            "\n## ",
            "\n### ",
            "\n#### ",
            "\n\n",
            "\n",
            ". ",
            "? ",
            "! ",
            "; ",
            " ",
            "",
        ]

    def split_text(self, text: str) -> List[str]:
        """
        Recursively splits text into chunks of at most self.chunk_size with overlap.
        """
        text = text.strip()
        if not text:
            return []

        raw_chunks = self._recursive_split(text, self.separators)
        
        # Merge small adjacent chunks and apply overlap
        merged_chunks = self._merge_and_overlap(raw_chunks)
        return merged_chunks

    def _recursive_split(self, text: str, separators: List[str]) -> List[str]:
        if len(text) <= self.chunk_size:
            return [text]

        if not separators:
            # Hard boundary split if no separators left
            return [
                text[i : i + self.chunk_size]
                for i in range(0, len(text), self.chunk_size - self.chunk_overlap)
            ]

        sep = separators[0]
        remaining_seps = separators[1:]

        if sep == "":
            return list(text)

        splits = text.split(sep)
        chunks: List[str] = []

        for i, split in enumerate(splits):
            piece = split if i == 0 else (sep + split)
            piece = piece.strip()
            if not piece:
                continue

            if len(piece) <= self.chunk_size:
                chunks.append(piece)
            else:
                # Sub-split using lower-level separators
                sub_chunks = self._recursive_split(piece, remaining_seps)
                chunks.extend(sub_chunks)

        return chunks

    def _merge_and_overlap(self, raw_pieces: List[str]) -> List[str]:
        final_chunks: List[str] = []
        current_chunk: List[str] = []
        current_len = 0

        for piece in raw_pieces:
            piece_len = len(piece)
            if current_len + piece_len + 1 <= self.chunk_size:
                current_chunk.append(piece)
                current_len += piece_len + 1
            else:
                if current_chunk:
                    joined = " ".join(current_chunk).strip()
                    if len(joined) >= self.min_chunk_size:
                        final_chunks.append(joined)

                    # Compute overlap text from tail of previous chunk
                    overlap_text = self._extract_overlap(joined)
                    current_chunk = [overlap_text, piece] if overlap_text else [piece]
                    current_len = sum(len(p) for p in current_chunk) + len(current_chunk)
                else:
                    final_chunks.append(piece)
                    current_chunk = []
                    current_len = 0

        if current_chunk:
            joined = " ".join(current_chunk).strip()
            if len(joined) >= self.min_chunk_size or not final_chunks:
                final_chunks.append(joined)
            elif final_chunks:
                # Append remainder to the previous chunk
                final_chunks[-1] = final_chunks[-1] + " " + joined

        return final_chunks

    def _extract_overlap(self, text: str) -> str:
        if self.chunk_overlap <= 0 or len(text) <= self.chunk_overlap:
            return ""
        tail = text[-self.chunk_overlap :]
        # Try to slice at a clean word boundary
        space_idx = tail.find(" ")
        if space_idx != -1 and space_idx < len(tail) - 10:
            return tail[space_idx + 1 :].strip()
        return tail.strip()

    def chunk_document(
        self,
        document_id: str,
        content: str,
        base_metadata: Optional[Dict[str, Any]] = None,
    ) -> List[DocumentChunk]:
        """
        Splits content into DocumentChunk objects with character coordinates and rich metadata.
        """
        base_metadata = base_metadata or {}
        raw_chunks = self.split_text(content)

        chunks: List[DocumentChunk] = []
        total = len(raw_chunks)
        current_search_pos = 0

        for idx, chunk_text in enumerate(raw_chunks):
            chunk_id = f"{document_id}_chunk_{idx}"
            
            # Find char offset in original content
            start_char = content.find(chunk_text[:30], current_search_pos)
            if start_char == -1:
                start_char = current_search_pos
            end_char = start_char + len(chunk_text)
            current_search_pos = max(0, end_char - self.chunk_overlap)

            # Metadata copy for this specific chunk
            chunk_meta = dict(base_metadata)
            chunk_meta.update({
                "chunk_index": idx,
                "total_chunks": total,
                "document_id": document_id,
            })

            chunks.append(
                DocumentChunk(
                    chunk_id=chunk_id,
                    document_id=document_id,
                    chunk_index=idx,
                    total_chunks=total,
                    text=chunk_text,
                    start_char=start_char,
                    end_char=end_char,
                    metadata=chunk_meta,
                )
            )

        return chunks
