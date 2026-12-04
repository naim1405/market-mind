from typing import Annotated

from sqlalchemy.ext.asyncio import AsyncSession
from taskiq import TaskiqDepends

from app.core.http import http_client
from app.db.session import SessionLocal
from app.integrations.embeddings.dependencies import get_embedding_client
from app.modules.customers.repositories import CustomerRepository
from app.modules.delivery.repositories import DeliveryRepository
from app.modules.facebook.client import FacebookClient
from app.modules.facebook.webhook.services import WebhookService
from app.modules.knowledge.repositories import KnowledgeRepository
from app.modules.knowledge.services import KnowledgeService
from app.modules.messages.repositories import MessageRepository
from app.modules.orders.repositories import OrderRepository
from app.modules.orders.services import OrderService
from app.modules.pages.repositories import PagesRepository
from app.modules.products.repositories import ProductRepository
from app.modules.products.services import ProductService


async def get_worker_session():
    async with SessionLocal() as session:
        yield session  # commit stays in the task, like now


WorkerSessionDep = Annotated[AsyncSession, TaskiqDepends(get_worker_session)]


def get_product_repo(session: WorkerSessionDep) -> ProductRepository:
    return ProductRepository(session)


def get_customer_repo(session: WorkerSessionDep) -> CustomerRepository:
    return CustomerRepository(session)


def get_webhook_service(
    session: WorkerSessionDep,
    product_repo: Annotated[ProductRepository, TaskiqDepends(get_product_repo)],
    customer_repo: Annotated[CustomerRepository, TaskiqDepends(get_customer_repo)],
) -> WebhookService:
    return WebhookService(
        session=session,
        facebook_client=FacebookClient(http_client),
        pages_repo=PagesRepository(session),
        customer_repo=customer_repo,
        message_repo=MessageRepository(session),
        product_service=ProductService(product_repo),
        order_service=OrderService(
            OrderRepository(session),
            product_repo,
            customer_repo,
            DeliveryRepository(session),
        ),
        knowledge_service=KnowledgeService(
            knowledge_repo=KnowledgeRepository(session),
            embedding_client=get_embedding_client(),
        ),
    )


def get_knowledge_repo(session: WorkerSessionDep) -> KnowledgeRepository:
    return KnowledgeRepository(session)


def get_knowledge_service(
    knowledge_repo: Annotated[KnowledgeRepository, TaskiqDepends(get_knowledge_repo)],
) -> KnowledgeService:
    return KnowledgeService(knowledge_repo, embedding_client=get_embedding_client())
