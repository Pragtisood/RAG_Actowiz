from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas.query_schema import QueryRequest, QueryResponse
from app.services.semantic_search_service import semantic_search

router = APIRouter(tags=["query"])


@router.post("/query", response_model=QueryResponse)
def query_documents(request: QueryRequest, db: Session = Depends(get_db)):
    """
    Semantic retrieval: embed query → vector similarity → top-K ranked chunks.

    Optional `filters` narrow the search space before vector comparison (efficient
    at scale). Results include `rank`, `score`, and document metadata.
    """
    filters = request.filters
    results = semantic_search(
        query=request.query,
        db=db,
        top_k=request.top_k,
        min_score=request.min_score,
        document_id=filters.document_id if filters else None,
        filename=filters.filename if filters else None,
        file_type=filters.file_type if filters else None,
    )

    return QueryResponse(
        query=request.query,
        results_count=len(results),
        results=results,
    )
