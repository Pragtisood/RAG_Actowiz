from sentence_transformers import SentenceTransformer
from sklearn.preprocessing import normalize

from app.config.search_config import EMBEDDING_MODEL

_model = SentenceTransformer(EMBEDDING_MODEL)


def _encode_and_normalize(text: str) -> list[float]:
    embedding = _model.encode(text, show_progress_bar=False)
    embedding = normalize([embedding])[0]
    return embedding.tolist()


def generate_embedding(text: str) -> list[float]:
    """Embedding for document chunks at index time."""
    return _encode_and_normalize(text)


def generate_query_embedding(query: str) -> list[float]:
    """Embedding for natural-language search queries."""
    return _encode_and_normalize(query.strip())
