import uuid

from sqlalchemy import exists, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.delivery.models import DeliveryRate
from app.modules.knowledge.models import KnowledgeEntry, KnowledgeType
from app.modules.pages.models import Pages
from app.modules.pages.schemas import PageCreate
from app.modules.products.models import Product


class PagesRepository:
    def __init__(self, session: AsyncSession):
        self.db_session = session

    # upsert page
    async def upsert_page(self, page_data: PageCreate) -> Pages:
        stmt = (
            insert(Pages)
            .values(
                name=page_data.name,
                facebook_id=page_data.facebook_id,
                access_token=page_data.access_token,
                user_id=page_data.user_id,
            )
            .on_conflict_do_update(
                index_elements=[Pages.facebook_id],
                set_={
                    "name": page_data.name,
                    "facebook_id": page_data.facebook_id,
                    "access_token": page_data.access_token,
                    "user_id": page_data.user_id,
                },
            )
            .returning(Pages)
        )

        result = await self.db_session.execute(stmt)
        return result.scalar_one()

    # get page by facebook page id
    async def get_page_by_id(self, page_id: uuid.UUID) -> Pages | None:
        return await self.db_session.get(Pages, page_id)

    async def get_page_by_facebook_id(self, facebook_id: str) -> Pages | None:
        stmt = select(Pages).where(Pages.facebook_id == facebook_id)
        result = await self.db_session.execute(stmt)
        return result.scalar_one_or_none()

    # the page only if it belongs to this user
    async def get_user_page(self, page_id: uuid.UUID, user_id: uuid.UUID) -> Pages | None:
        stmt = select(Pages).where(Pages.id == page_id, Pages.user_id == user_id)
        result = await self.db_session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_user_pages(self, user_id: uuid.UUID) -> list[Pages]:
        stmt = select(Pages).where(Pages.user_id == user_id).order_by(Pages.name)
        result = await self.db_session.execute(stmt)
        return list(result.scalars().all())


    async def has_products(self, page_id: uuid.UUID) -> bool:
        stmt = select(exists().where(Product.page_id == page_id))
        return bool(await self.db_session.scalar(stmt))

    async def knowledge_types(self, page_id: uuid.UUID) -> set[KnowledgeType]:
        stmt = select(KnowledgeEntry.type).where(KnowledgeEntry.page_id == page_id).distinct()
        return set((await self.db_session.scalars(stmt)).all())

    async def count_delivery_rates(self, page_id: uuid.UUID) -> int:
        stmt = select(func.count()).where(DeliveryRate.page_id == page_id)
        return await self.db_session.scalar(stmt) or 0
