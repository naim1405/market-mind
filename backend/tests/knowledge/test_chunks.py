import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.modules.knowledge.models import KnowledgeChunk, KnowledgeEntry, KnowledgeType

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
