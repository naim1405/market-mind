import uuid

from app.core.exceptions.errors import BadRequestError, NotFoundError
from app.modules.knowledge.models import KnowledgeType
from app.modules.orders.models import DeliveryZone
from app.modules.pages.models import Pages
from app.modules.pages.repositories import PagesRepository
from app.modules.pages.schemas import PageSettingsUpdate, SetupProgress

# what a customer will ask about before buying; FAQs and privacy are nice to have
REQUIRED_KNOWLEDGE = (
    KnowledgeType.SHOP_INFO,
    KnowledgeType.SHIPPING_POLICY,
    KnowledgeType.RETURN_POLICY,
)


class PagesService:
    def __init__(self, pages_repo: PagesRepository):
        self.pages_repo = pages_repo

    async def _get_page(self, page_id: uuid.UUID) -> Pages:
        page = await self.pages_repo.get_page_by_id(page_id)
        if not page:
            raise NotFoundError("Page")
        return page

    async def setup_progress(self, page_id: uuid.UUID) -> SetupProgress:
        page = await self._get_page(page_id)
        has_products = await self.pages_repo.has_products(page_id)
        written = await self.pages_repo.knowledge_types(page_id)
        missing = [t for t in REQUIRED_KNOWLEDGE if t not in written]
        delivery_set = await self.pages_repo.count_delivery_rates(page_id) == len(
            DeliveryZone
        )
        return SetupProgress(
            has_products=has_products,
            missing_knowledge=missing,
            delivery_set=delivery_set,
            tested=page.tested_at is not None,
            ready=has_products and not missing and delivery_set,
            assistant_enabled=page.assistant_enabled,
        )

    async def update_page(self, page_id: uuid.UUID, data: PageSettingsUpdate) -> Pages:
        page = await self._get_page(page_id)
        # the assistant can't sell without products, policies and delivery charges
        going_live = data.assistant_enabled and not page.assistant_enabled
        if going_live and not (await self.setup_progress(page_id)).ready:
            raise BadRequestError("Finish the setup checklist before going live")
        if data.assistant_enabled is not None:
            page.assistant_enabled = data.assistant_enabled
        await self.pages_repo.db_session.flush()
        # updated_at is set by the db; reload it so the response can read it
        await self.pages_repo.db_session.refresh(page)
        return page
