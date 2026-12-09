from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.core.config import get_settings
from app.integrations.embeddings.client import (
    Embedder,
    EmbeddingClient,
    GoogleEmbeddingClient,
)


@lru_cache
def get_embedding_client() -> Embedder:
    # chosen per deployment, never per request: the two models' vectors don't mix
    settings = get_settings()
    if settings.EMBEDDINGS_URL:
        return EmbeddingClient(base_url=settings.EMBEDDINGS_URL)
    return GoogleEmbeddingClient(
        settings.EMBEDDING_MODEL, settings.AI_API_KEY, settings.EMBEDDING_DIM
    )


EmbeddingDep = Annotated[Embedder, Depends(get_embedding_client)]
