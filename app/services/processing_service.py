from datetime import datetime

from sqlalchemy.orm import Session

from app.db.database import SessionLocal
from app.models.chunk_model import Chunk
from app.models.document_model import Document
from app.services.chunk_service import chunk_text
from app.services.embedding_service import generate_embedding
from app.services.extract_service import extract_text


def process_document(document_id: str, db: Session | None = None) -> None:
    own_session = db is None
    if own_session:
        db = SessionLocal()

    document = (
        db.query(Document)
        .filter(Document.id == document_id, Document.is_deleted.is_(False))
        .first()
    )
    if not document:
        if own_session:
            db.close()
        return

    try:
        document.status = "processing"
        document.error_message = None
        document.updated_at = datetime.utcnow()
        db.commit()

        text = extract_text(document.filepath)
        if not text.strip():
            raise ValueError("No text could be extracted from the document")

        chunks = chunk_text(text, file_type=document.file_type)
        if not chunks:
            raise ValueError("Document produced no chunks after splitting")

        db.query(Chunk).filter(Chunk.document_id == document.id).delete()

        for index, chunk in enumerate(chunks):
            embedding = generate_embedding(chunk)
            db.add(
                Chunk(
                    document_id=document.id,
                    chunk_index=index,
                    chunk_text=chunk,
                    embedding=embedding,
                )
            )

        db.commit()

        document.status = "completed"
        document.chunks_count = len(chunks)
        document.updated_at = datetime.utcnow()
        db.commit()

    except Exception as e:
        document.status = "failed"
        document.error_message = str(e)
        document.updated_at = datetime.utcnow()
        db.commit()

    finally:
        if own_session:
            db.close()
