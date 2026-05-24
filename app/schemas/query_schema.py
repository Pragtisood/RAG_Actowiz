from typing import Literal, Optional

from pydantic import BaseModel, Field


class QueryFilters(BaseModel):
    document_id: Optional[str] = None
    filename: Optional[str] = Field(
        default=None,
        description="Partial, case-insensitive match on document filename",
    )
    file_type: Optional[Literal["pdf", "markdown", "text", "code"]] = None


class QueryRequest(BaseModel):
    query: str = Field(..., description="Natural-language search query")
    top_k: int = Field(default=5, ge=1, le=50, description="Number of top chunks to retrieve")
    min_score: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Minimum relevance score (1 - cosine distance)",
    )
    filters: Optional[QueryFilters] = Field(
        default=None,
        description="Optional metadata filters applied before vector search",
    )


class ChunkResult(BaseModel):
    rank: int
    chunk_id: int
    chunk_index: int
    chunk_text: str
    document_id: str
    filename: str
    file_type: str
    score: float
    distance: float


class QueryResponse(BaseModel):
    query: str
    results_count: int
    results: list[ChunkResult]
