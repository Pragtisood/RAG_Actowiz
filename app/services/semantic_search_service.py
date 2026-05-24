"""
Semantic Search Service (Part 2)

Pipeline:
  1. Generate query embedding
  2. Apply metadata filters (pre-filter documents when possible)
  3. Vector similarity search (cosine distance via pgvector + HNSW index)
  4. Return top-K ranked chunks
"""

from dataclasses import dataclass
from typing import Literal, Optional

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.config.search_config import (
    DEFAULT_MIN_SCORE,
    DEFAULT_TOP_K,
    HNSW_EF_SEARCH,
    MAX_TOP_K,
)
from app.models.chunk_model import Chunk
from app.models.document_model import Document
from app.services.embedding_service import generate_query_embedding

FileType = Literal["pdf", "markdown", "text", "code"]


@dataclass
class MetadataFilters:
    document_id: Optional[str] = None
    filename: Optional[str] = None
    file_type: Optional[FileType] = None

    def is_empty(self) -> bool:
        return not any([self.document_id, self.filename, self.file_type])


@dataclass
class SearchRequest:
    query: str
    top_k: int = DEFAULT_TOP_K
    filters: Optional[MetadataFilters] = None
    min_score: float = DEFAULT_MIN_SCORE


class SemanticSearchService:
    """
    Retrieves semantically relevant document chunks using pgvector.

    Large-scale behavior:
    - HNSW index on chunk embeddings for sub-linear ANN search
    - Metadata filters applied in SQL before LIMIT (smaller candidate set)
    - Two-phase path: resolve document IDs first when filters are selective
    - HNSW ef_search tuned per query session for recall/latency balance
    """

    def __init__(self, db: Session):
        self.db = db

    def search(self, request: SearchRequest) -> list[dict]:
        query = request.query.strip()
        if not query:
            return []

        top_k = min(max(request.top_k, 1), MAX_TOP_K)
        filters = request.filters or MetadataFilters()

        query_embedding = generate_query_embedding(query)
        self._set_hnsw_ef_search()

        stmt = self._build_search_statement(query_embedding, filters)
        rows = self.db.execute(stmt.limit(top_k)).fetchall()

        return self._format_ranked_results(rows, request.min_score)

    def _set_hnsw_ef_search(self) -> None:
        """Improve HNSW recall for each search without changing global DB settings."""
        try:
            self.db.execute(
                text("SET LOCAL hnsw.ef_search = :ef"),
                {"ef": HNSW_EF_SEARCH},
            )
        except Exception:
            pass

    def _active_documents_filter(self):
        return (
            Document.is_deleted.is_(False),
            Document.status == "completed",
        )

    def _resolve_document_ids(self, filters: MetadataFilters) -> list[str] | None:
        """
        Pre-filter document IDs when metadata filters are present.
        Returns None when no document-level filters (search all active docs).
        """
        if filters.is_empty():
            return None

        stmt = select(Document.id).where(*self._active_documents_filter())

        if filters.document_id:
            stmt = stmt.where(Document.id == filters.document_id)
        if filters.filename:
            stmt = stmt.where(Document.filename.ilike(f"%{filters.filename}%"))
        if filters.file_type:
            stmt = stmt.where(Document.file_type == filters.file_type)

        return list(self.db.scalars(stmt).all())

    def _build_search_statement(
        self,
        query_embedding: list[float],
        filters: MetadataFilters,
    ):
        distance = Chunk.embedding.cosine_distance(query_embedding).label(
            "distance"
        )

        stmt = (
            select(
                Chunk.id,
                Chunk.chunk_text,
                Chunk.chunk_index,
                Chunk.document_id,
                Document.filename,
                Document.file_type,
                distance,
            )
            .join(Document, Chunk.document_id == Document.id)
            .where(*self._active_documents_filter())
            .order_by(distance)
        )

        doc_ids = self._resolve_document_ids(filters)
        if doc_ids is not None:
            if not doc_ids:
                return stmt.where(False)
            stmt = stmt.where(Chunk.document_id.in_(doc_ids))

        return stmt

    @staticmethod
    def _format_ranked_results(rows, min_score: float) -> list[dict]:
        ranked = []
        for row in rows:
            distance = float(row.distance)
            score = round(1 - distance, 4)
            if score < min_score:
                continue
            ranked.append(
                {
                    "rank": len(ranked) + 1,
                    "chunk_id": row.id,
                    "chunk_index": row.chunk_index,
                    "chunk_text": row.chunk_text,
                    "document_id": row.document_id,
                    "filename": row.filename,
                    "file_type": row.file_type,
                    "score": score,
                    "distance": distance,
                }
            )
        return ranked


def semantic_search(
    query: str,
    db: Session,
    top_k: int = DEFAULT_TOP_K,
    document_id: str | None = None,
    filename: str | None = None,
    file_type: str | None = None,
    min_score: float = DEFAULT_MIN_SCORE,
) -> list[dict]:
    """Convenience wrapper used by the query API."""
    filters = MetadataFilters(
        document_id=document_id,
        filename=filename,
        file_type=file_type,
    )
    service = SemanticSearchService(db)
    return service.search(
        SearchRequest(
            query=query,
            top_k=top_k,
            filters=filters,
            min_score=min_score,
        )
    )
