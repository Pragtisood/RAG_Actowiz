from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class DocumentResponse(BaseModel):
    id: str
    filename: str
    file_type: str
    file_size: int
    status: str
    chunks_count: int = 0
    created_at: datetime
    message: str = Field(
        default="Document accepted. Processing runs asynchronously in the background."
    )

    class Config:
        from_attributes = True


class DocumentStatusResponse(BaseModel):
    id: str
    filename: str
    file_type: str
    file_size: int
    status: str
    chunks_count: int
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None


class DeleteDocumentResponse(BaseModel):
    found: bool
    id: str
    delete_type: str
    message: str
    explanation: Optional[str] = None
    deleted_at: Optional[str] = None
    details: dict = Field(default_factory=dict)
    partial_failures: list = Field(default_factory=list)
