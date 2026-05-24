from sqlalchemy import inspect, text

from app.db.database import engine


def _column_names(inspector, table: str) -> set[str]:
    return {col["name"] for col in inspector.get_columns(table)}


def ensure_schema() -> None:
    """Add new columns to existing tables without dropping data."""
    inspector = inspect(engine)
    if "documents" not in inspector.get_table_names():
        return

    doc_cols = _column_names(inspector, "documents")
    doc_alters = []

    if "file_type" not in doc_cols:
        doc_alters.append("ADD COLUMN file_type VARCHAR DEFAULT 'text'")
    if "file_size" not in doc_cols:
        doc_alters.append("ADD COLUMN file_size INTEGER DEFAULT 0")
    if "error_message" not in doc_cols:
        doc_alters.append("ADD COLUMN error_message TEXT")
    if "is_deleted" not in doc_cols:
        doc_alters.append(
            "ADD COLUMN is_deleted BOOLEAN NOT NULL DEFAULT FALSE"
        )
    if "deleted_at" not in doc_cols:
        doc_alters.append("ADD COLUMN deleted_at TIMESTAMP")
    if "updated_at" not in doc_cols:
        doc_alters.append("ADD COLUMN updated_at TIMESTAMP")

    if "chunks" in inspector.get_table_names():
        chunk_cols = _column_names(inspector, "chunks")
        if "chunk_index" not in chunk_cols:
            with engine.begin() as conn:
                conn.execute(
                    text(
                        "ALTER TABLE chunks "
                        "ADD COLUMN chunk_index INTEGER NOT NULL DEFAULT 0"
                    )
                )

    if doc_alters:
        alter_sql = "ALTER TABLE documents " + ", ".join(doc_alters)
        with engine.begin() as conn:
            conn.execute(text(alter_sql))
