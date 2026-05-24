"""Backward-compatible entry point — delegates to SemanticSearchService."""

from app.services.semantic_search_service import (
    MetadataFilters,
    SearchRequest,
    SemanticSearchService,
    semantic_search,
)

__all__ = [
    "MetadataFilters",
    "SearchRequest",
    "SemanticSearchService",
    "semantic_search",
]
