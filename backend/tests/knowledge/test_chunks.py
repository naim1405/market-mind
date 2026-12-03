import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.modules.knowledge.models import KnowledgeChunk, KnowledgeEntry, KnowledgeType
from app.modules.knowledge.repositories import KnowledgeRepository

pytestmark = pytest.mark.anyio

VECTOR = [0.1] * get_settings().EMBEDDING_DIM


def chunk(page, **source):
    return KnowledgeChunk(page_id=page.id, chunk_index=0, content="c", embedding=VECTOR, **source)


async def test_chunks_cascade_with_their_source(db_session, page, product):
    entry = KnowledgeEntry(page_id=page.id, type=KnowledgeType.FAQ, title="t", content="c")
    db_session.add(entry)
    await db_session.flush()
    db_session.add_all([chunk(page, entry_id=entry.id), chunk(page, product_id=product.id)])
    await db_session.flush()

    await db_session.delete(entry)
    await db_session.delete(product)
    await db_session.flush()
    assert (await db_session.scalars(select(KnowledgeChunk))).all() == []


@pytest.mark.parametrize("both", [True, False])
async def test_chunk_needs_exactly_one_source(db_session, page, product, both):
    entry = KnowledgeEntry(page_id=page.id, type=KnowledgeType.FAQ, title="t", content="c")
    db_session.add(entry)
    await db_session.flush()
    source = {"entry_id": entry.id, "product_id": product.id} if both else {}
    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            db_session.add(chunk(page, **source))


async def test_replace_chunks_swaps_only_that_source(db_session, page, product):
    repo = KnowledgeRepository(db_session)
    entry = KnowledgeEntry(page_id=page.id, type=KnowledgeType.FAQ, title="t", content="c")
    db_session.add(entry)
    await db_session.flush()
    await repo.replace_chunks(page.id, [("product", VECTOR)], product_id=product.id)

    await repo.replace_chunks(page.id, [("a", VECTOR), ("b", VECTOR)], entry_id=entry.id)
    await repo.replace_chunks(page.id, [("new", VECTOR)], entry_id=entry.id)

    assert [(c.chunk_index, c.content) for c in await repo.list_chunks(entry_id=entry.id)] == [(0, "new")]
    assert [c.content for c in await repo.list_chunks(product_id=product.id)] == ["product"]

    await repo.delete_chunks(entry_id=entry.id)
    assert await repo.list_chunks(entry_id=entry.id) == []
    assert len(await repo.list_chunks(product_id=product.id)) == 1


async def test_chunk_methods_need_exactly_one_source(db_session):
    repo = KnowledgeRepository(db_session)
    with pytest.raises(ValueError):
        await repo.list_chunks()


class FakeEmbeddings:
    def __init__(self):
        self.calls: list[tuple[str, str]] = []

    async def embed_document(self, title: str, text: str) -> list[float]:
        self.calls.append((title, text))
        return VECTOR


async def ingest(db_session, page, **fields):
    from app.modules.knowledge.services import KnowledgeService

    entry = KnowledgeEntry(page_id=page.id, **fields)
    db_session.add(entry)
    await db_session.flush()
    fake = FakeEmbeddings()
    repo = KnowledgeRepository(db_session)
    await KnowledgeService(repo, embedding_client=fake).ingest_entry(entry.id)
    return fake, await repo.list_chunks(entry_id=entry.id)


async def test_ingest_keeps_a_faq_whole(db_session, page):
    answer = "Yes. " * 300  # longer than a policy chunk, still one chunk
    fake, chunks = await ingest(db_session, page, type=KnowledgeType.FAQ, title="COD?", content=answer)
    assert fake.calls == [("COD?", answer)]
    assert [c.content for c in chunks] == [f"COD?\n{answer}"]


async def test_ingest_splits_a_policy_and_titles_every_chunk(db_session, page):
    content = "\n\n".join(f"Rule {i}. " + "Items must be unused. " * 30 for i in range(5))
    fake, chunks = await ingest(
        db_session, page, type=KnowledgeType.RETURN_POLICY, title="Return policy", content=content
    )
    assert len(chunks) > 1
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
    assert all(title == "Return policy" for title, _ in fake.calls)
    assert all(c.content.startswith("Return policy\n") and len(c.content) <= 1000 + 20 for c in chunks)


async def test_ingest_of_a_deleted_entry_is_a_no_op(db_session):
    import uuid

    from app.modules.knowledge.services import KnowledgeService

    fake = FakeEmbeddings()
    await KnowledgeService(KnowledgeRepository(db_session), embedding_client=fake).ingest_entry(uuid.uuid4())
    assert fake.calls == []
