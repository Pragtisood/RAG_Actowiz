"""Configuration for semantic vector retrieval."""

# Retrieval defaults
DEFAULT_TOP_K = 5
MAX_TOP_K = 50

# Embedding model (must match Chunk.embedding dimension = 384)
EMBEDDING_MODEL = "all-MiniLM-L6-v2"
EMBEDDING_DIMENSION = 384

# pgvector HNSW index — tuned for larger corpora (100k+ chunks)
HNSW_M = 16
HNSW_EF_CONSTRUCTION = 64
HNSW_EF_SEARCH = 40

# Only return matches above this cosine similarity (1 - cosine_distance)
DEFAULT_MIN_SCORE = 0.0
