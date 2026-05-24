from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas.document_schema import (
    DeleteDocumentResponse,
    DocumentResponse,
    DocumentStatusResponse,
)
from app.services.delete_service import delete_document
from app.services.document_service import get_document, save_document
from app.services.processing_service import process_document

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", response_model=DocumentResponse, status_code=202)
def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(..., description="PDF, markdown, text, or code file"),
    db: Session = Depends(get_db),
):
    """
    Upload a document for asynchronous processing.

    Supported types: PDF, markdown (.md), plain text, and common code extensions.
    The API returns immediately; extraction, chunking, and embedding run in the background.
    """
    document = save_document(db, file)

    background_tasks.add_task(process_document, document.id)

    return DocumentResponse(
        id=document.id,
        filename=document.filename,
        file_type=document.file_type,
        file_size=document.file_size,
        status=document.status,
        chunks_count=document.chunks_count,
        created_at=document.created_at,
    )


@router.get("/{document_id}", response_model=DocumentStatusResponse)
def get_document_status(document_id: str, db: Session = Depends(get_db)):
    document = get_document(db, document_id)

    if not document:
        raise HTTPException(status_code=404, detail="Document not found")

    return document


@router.delete("/{document_id}", response_model=DeleteDocumentResponse)
def remove_document(
    document_id: str,
    permanent: bool = Query(
        default=False,
        description=(
            "false (default): soft delete — hide from search, keep chunks/file. "
            "true: hard delete — permanently remove metadata, chunks, and file."
        ),
    ),
    db: Session = Depends(get_db),
):
    """
    Delete a document and its associated data.

    **Soft delete (default):** sets `is_deleted` and hides the document from search.
    Chunks and the file remain for audit or recovery.

    **Hard delete (`permanent=true`):** removes chunks, metadata, and the uploaded file.
    Partial failures (e.g. file already removed) are reported without rolling back DB deletes.
    """
    result = delete_document(db, document_id, permanent=permanent)
    if not result["found"]:
        raise HTTPException(status_code=404, detail=result["message"])
    return result
