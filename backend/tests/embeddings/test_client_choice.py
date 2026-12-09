from app.core.config import get_settings
from app.integrations.embeddings import dependencies
from app.integrations.embeddings.client import EmbeddingClient, GoogleEmbeddingClient


def pick(monkeypatch, url):
    monkeypatch.setattr(get_settings(), "EMBEDDINGS_URL", url)
    dependencies.get_embedding_client.cache_clear()
    try:
        return dependencies.get_embedding_client()
    finally:
        dependencies.get_embedding_client.cache_clear()


def test_local_embedder_when_url_set(monkeypatch):
    client = pick(monkeypatch, "http://embedder")
    assert isinstance(client, EmbeddingClient) and client.base_url == "http://embedder"


def test_google_when_url_empty(monkeypatch):
    for url in (None, ""):
        client = pick(monkeypatch, url)
        assert isinstance(client, GoogleEmbeddingClient)
        assert client.dim == get_settings().EMBEDDING_DIM  # fits the vector column
