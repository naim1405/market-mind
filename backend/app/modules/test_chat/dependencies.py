from typing import Annotated

from fastapi import Depends

from app.db.session import SessionDep
from app.modules.knowledge.dependencies import KnowledgeServiceDep
from app.modules.orders.dependencies import OrderServiceDep
from app.modules.pages.dependencies import PagesServiceDep
from app.modules.products.dependencies import ProductServiceDep
from app.modules.test_chat.services import TestChatService


def get_test_chat_service(
    session: SessionDep,
    pages_service: PagesServiceDep,
    product_service: ProductServiceDep,
    order_service: OrderServiceDep,
    knowledge_service: KnowledgeServiceDep,
) -> TestChatService:
    return TestChatService(
        session=session,
        pages_service=pages_service,
        product_service=product_service,
        order_service=order_service,
        knowledge_service=knowledge_service,
    )


TestChatServiceDep = Annotated[TestChatService, Depends(get_test_chat_service)]
