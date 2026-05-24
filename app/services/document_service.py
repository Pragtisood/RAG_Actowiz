import os
import shutil
import uuid

from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.constants import ALLOWED_EXTENSIONS
from app.models.document_model import Document

UPLOAD_DIR = "uploaded_files"
os.makedirs(UPLOAD_DIR, exist_ok=True)


def _resolve_file_type(filename: str) -> str:
    ext = os.path.splitext(filename)[1].lower()
    file_type = ALLOWED_EXTENSIONS.get(ext)
    if not file_type:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported file type '{ext or '(none)'}'. "
                f"Allowed extensions: {allowed}"
            ),
        )
    return file_type


def save_document(db: Session, file: UploadFile) -> Document:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")

    file_type = _resolve_file_type(file.filename)
    unique_name = f"{uuid.uuid4()}_{file.filename}"
    file_path = os.path.join(UPLOAD_DIR, unique_name)

    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    file_size = os.path.getsize(file_path)

    document = Document(
        filename=file.filename,
        filepath=file_path,
        file_type=file_type,
        file_size=file_size,
        status="uploaded",
    )

    db.add(document)
    db.commit()
    db.refresh(document)
    return document


def get_document(db: Session, document_id: str) -> Document | None:
    return (
        db.query(Document)
        .filter(Document.id == document_id, Document.is_deleted.is_(False))
        .first()
    )
