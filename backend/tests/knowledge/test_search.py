import pytest

from app.core.config import get_settings
from app.integrations.embeddings.dependencies import get_embedding_client
from app.main import app
from app.modules.knowledge.models import KnowledgeChunk, KnowledgeEntry, KnowledgeType
from app.modules.pages.models import Pages

pytestmark = pytest.mark.anyio

DIM = get_settings().EMBEDDING_DIM


def axis(i: int) -> list[float]:
    v = [0.0] * DIM
    v[i] = 1.0
    return v


class FakeEmbeddings:
    # the query text picks the vector, so the expected ranking is known
    async def embed_query(self, question: str) -> list[float]:
        return axis(0) if "cod" in question else axis(1)


@pytest.fixture
def fake_embeddings():
    app.dependency_overrides[get_embedding_client] = FakeEmbeddings
    yield
    app.dependency_overrides.pop(get_embedding_client, None)


async def add_entry_with_chunk(db_session, page, title, vector):
    entry = KnowledgeEntry(page_id=page.id, type=KnowledgeType.FAQ, title=title, content="c")
    db_session.add(entry)
    await db_session.flush()
    db_session.add(KnowledgeChunk(page_id=page.id, entry_id=entry.id, chunk_index=0, content=title, embedding=vector))
    await db_session.flush()
    return entry


def search(client, page, q, **params):
    return client.get(f"/api/v1/pages/{page.id}/knowledge/search", params={"q": q, **params})


async def test_search_returns_closest_chunks_of_this_page_only(client, page, db_session, fake_embeddings):
    cod = await add_entry_with_chunk(db_session, page, "Cash on delivery?", axis(0))
    await add_entry_with_chunk(db_session, page, "Return policy", axis(1))
    # same vector as the best match, but another page: must never show up
    other = Pages(facebook_id="fb-page-7", name="Other", access_token="t", user_id=page.user_id)
    db_session.add(other)
    await db_session.flush()
    await add_entry_with_chunk(db_session, other, "Other shop COD", axis(0))

    res = await search(client, page, "cod please")
    assert res.status_code == 200
    body = res.json()
    assert [r["content"] for r in body] == ["Cash on delivery?", "Return policy"]
    assert body[0]["entry_id"] == str(cod.id) and body[0]["product_id"] is None
    assert body[0]["distance"] == pytest.approx(0) and body[1]["distance"] == pytest.approx(1)


async def test_search_limit(client, page, db_session, fake_embeddings):
    for i in range(3):
        await add_entry_with_chunk(db_session, page, f"faq {i}", axis(i))
    assert len((await search(client, page, "x", limit=2)).json()) == 2


@pytest.mark.parametrize("params", [{"q": ""}, {"q": "x" * 501}, {"q": "x", "limit": 21}])
async def test_search_rejects_bad_params(client, page, fake_embeddings, params):
    res = await client.get(f"/api/v1/pages/{page.id}/knowledge/search", params=params)
    assert res.status_code == 422


async def test_search_needs_auth(anon_client, page, fake_embeddings):
    res = await anon_client.get(f"/api/v1/pages/{page.id}/knowledge/search", params={"q": "x"})
    assert res.status_code == 401


async def test_exact_word_beats_a_closer_meaning(client, page, db_session, fake_embeddings):
    # "XL" query embeds to axis(1): the policy is closer in meaning, but only the shirt says XL
    await add_entry_with_chunk(db_session, page, "Return policy for all items", axis(1))
    await add_entry_with_chunk(db_session, page, "Polo shirt sizes M, L, XL", axis(5))

    body = (await search(client, page, "need XL", limit=1)).json()
    assert body[0]["content"] == "Polo shirt sizes M, L, XL"
    assert body[0]["distance"] == pytest.approx(1)  # still reported, from the vector side


async def test_keyword_search_matches_bangla(client, page, db_session, fake_embeddings):
    await add_entry_with_chunk(db_session, page, "Delivery policy", axis(1))
    await add_entry_with_chunk(db_session, page, "ক্যাশ অন ডেলিভারি সারা দেশে", axis(5))

    body = (await search(client, page, "ক্যাশ অন ডেলিভারি আছে?", limit=1)).json()
    assert body[0]["content"] == "ক্যাশ অন ডেলিভারি সারা দেশে"


async def test_keyword_search_ignores_other_pages_and_punctuation(client, page, db_session, fake_embeddings):
    other = Pages(facebook_id="fb-page-8", name="Other", access_token="t", user_id=page.user_id)
    db_session.add(other)
    await db_session.flush()
    await add_entry_with_chunk(db_session, other, "Polo XL", axis(1))
    # quotes, & and | must not break the tsquery
    res = await search(client, page, "XL & 'polo' | !!")
    assert res.status_code == 200 and res.json() == []


def test_rrf_prefers_chunks_found_by_both_searches():
    from types import SimpleNamespace

    from app.modules.knowledge.services import reciprocal_rank_fusion

    a, b, c = (SimpleNamespace(id=i) for i in "abc")
    semantic = [(a, 0.1), (b, 0.2)]
    keyword = [(c, 0.9), (b, 0.2)]
    # b is 2nd in both lists, which beats 1st in only one
    assert [chunk.id for chunk, _ in reciprocal_rank_fusion([semantic, keyword])] == ["b", "a", "c"]
