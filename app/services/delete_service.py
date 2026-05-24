import os
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.chunk_model import Chunk
from app.models.document_model import Document

SOFT_DELETE_EXPLANATION = (
    "Soft delete marks the document as deleted (is_deleted=true) and hides it "
    "from upload listings and semantic search. Chunks and the file on disk are "
    "retained so the document can be restored or audited later."
)

HARD_DELETE_EXPLANATION = (
    "Hard delete permanently removes chunk embeddings, document metadata, and "
    "the uploaded file from disk. This cannot be undone."
)


def delete_document(
    db: Session,
    document_id: str,
    permanent: bool = False,
) -> dict:
    document = db.query(Document).filter(Document.id == document_id).first()

    if not document:
        return {
            "found": False,
            "id": document_id,
            "delete_type": "hard" if permanent else "soft",
            "message": "Document not found",
            "details": {},
            "partial_failures": [],
        }

    if not permanent:
        return _soft_delete(db, document)

    return _hard_delete(db, document)


def _soft_delete(db: Session, document: Document) -> dict:
    details = {
        "metadata_marked_deleted": False,
        "chunks_removed": False,
        "file_removed": False,
    }
    partial_failures = []

    try:
        document.is_deleted = True
        document.deleted_at = datetime.utcnow()
        document.status = "deleted"
        document.updated_at = datetime.utcnow()
        db.commit()
        details["metadata_marked_deleted"] = True
    except Exception as e:
        db.rollback()
        partial_failures.append(
            {"step": "metadata_soft_delete", "error": str(e)}
        )

    return {
        "found": True,
        "id": document.id,
        "delete_type": "soft",
        "deleted_at": document.deleted_at.isoformat() if document.deleted_at else None,
        "message": "Document soft-deleted successfully",
        "explanation": SOFT_DELETE_EXPLANATION,
        "details": details,
        "partial_failures": partial_failures,
    }


def _hard_delete(db: Session, document: Document) -> dict:
    details = {
        "metadata_deleted": False,
        "chunks_deleted": 0,
        "file_removed": False,
    }
    partial_failures = []
    file_path = document.filepath
    doc_id = document.id

    try:
        chunks_deleted = (
            db.query(Chunk).filter(Chunk.document_id == doc_id).delete()
        )
        db.delete(document)
        db.commit()
        details["chunks_deleted"] = chunks_deleted
        details["metadata_deleted"] = True
    except Exception as e:
        db.rollback()
        partial_failures.append({"step": "database_delete", "error": str(e)})
        return {
            "found": True,
            "id": doc_id,
            "delete_type": "hard",
            "message": "Hard delete failed during database cleanup",
            "explanation": HARD_DELETE_EXPLANATION,
            "details": details,
            "partial_failures": partial_failures,
        }

    if file_path and os.path.isfile(file_path):
        try:
            os.remove(file_path)
            details["file_removed"] = True
        except OSError as e:
            partial_failures.append({"step": "file_removal", "error": str(e)})

    message = "Document permanently deleted"
    if partial_failures:
        message = (
            "Document removed from database; some cleanup steps failed "
            "(see partial_failures)"
        )

    return {
        "found": True,
        "id": doc_id,
        "delete_type": "hard",
        "message": message,
        "explanation": HARD_DELETE_EXPLANATION,
        "details": details,
        "partial_failures": partial_failures,
    }
