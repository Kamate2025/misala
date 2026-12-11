from functools import lru_cache
from math import sqrt

from django.conf import settings


class EmbeddingUnavailable(Exception):
    pass


@lru_cache(maxsize=1)
def embedding_model():
    from fastembed import TextEmbedding

    return TextEmbedding(model_name=settings.MATCH_EMBEDDING_MODEL)


def embed_texts(texts):
    if not texts:
        return []
    try:
        model = embedding_model()
        return [[float(value) for value in vector] for vector in model.embed(texts)]
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        raise EmbeddingUnavailable("The local embedding model is unavailable.") from exc


def cosine_similarity(left, right):
    if not left or not right or len(left) != len(right):
        return 0.0
    dot = sum(a * b for a, b in zip(left, right))
    left_length = sqrt(sum(value * value for value in left))
    right_length = sqrt(sum(value * value for value in right))
    if not left_length or not right_length:
        return 0.0
    return max(-1.0, min(1.0, dot / (left_length * right_length)))
