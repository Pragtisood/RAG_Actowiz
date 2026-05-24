from sqlalchemy import inspect, text

from app.config.search_config import HNSW_EF_CONSTRUCTION, HNSW_M
from app.db.database import engine


def ensure_search_indexes() -> None:
    """
    Create indexes that keep vector similarity search fast at scale.

    - HNSW on chunks.embedding: approximate nearest-neighbor (cosine)
    - B-tree on chunks.document_id: metadata-filtered searches
    - Partial index on documents: active, completed docs only
    """
    inspector = inspect(engine)
    if "chunks" not in inspector.get_table_names():
        return

    btree_indexes = [
        """
        CREATE INDEX IF NOT EXISTS ix_chunks_document_id
        ON chunks (document_id)
        """,
        """
        CREATE INDEX IF NOT EXISTS ix_documents_active_completed
        ON documents (status, is_deleted)
        WHERE is_deleted = FALSE AND status = 'completed'
        """,
    ]

    hnsw_index = f"""
        CREATE INDEX IF NOT EXISTS ix_chunks_embedding_hnsw
        ON chunks USING hnsw (embedding vector_cosine_ops)
        WITH (m = {HNSW_M}, ef_construction = {HNSW_EF_CONSTRUCTION})
    """

    ivfflat_fallback = """
        CREATE INDEX IF NOT EXISTS ix_chunks_embedding_ivfflat
        ON chunks USING ivfflat (embedding vector_cosine_ops)
        WITH (lists = 100)
    """

    with engine.begin() as conn:
        for stmt in btree_indexes:
            conn.execute(text(stmt))

        try:
            conn.execute(text(hnsw_index))
        except Exception:
            conn.execute(text(ivfflat_fallback))
