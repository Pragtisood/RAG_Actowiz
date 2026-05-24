from fastapi import FastAPI

from app.api.document_api import router as document_router
from app.api.query_api import router as query_router
from app.db.database import Base, engine
from app.db.migrations import ensure_schema
from app.db.search_indexes import ensure_search_indexes
from app.models.chunk_model import Chunk  # noqa: F401
from app.models.document_model import Document  # noqa: F401

Base.metadata.create_all(bind=engine)
ensure_schema()
ensure_search_indexes()

app = FastAPI(
    title="AI Knowledge Platform",
    description=(
        "Upload documents (PDF, markdown, text, code), index them asynchronously, "
        "query with semantic search and metadata filters, and delete with soft or hard delete."
    ),
)

app.include_router(document_router)
app.include_router(query_router)


@app.get("/")
def health_check():
    return {"message": "AI Knowledge Platform Running"}
