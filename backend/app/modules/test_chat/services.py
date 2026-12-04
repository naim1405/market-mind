import json
import uuid
from datetime import UTC, datetime

from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions.errors import BadRequestError
from app.integrations.llm.agent import run_agent
from app.integrations.llm.prompts import build_system_prompt
from app.integrations.llm.tools import ToolContext
from app.modules.customers.models import Customer
from app.modules.knowledge.services import KnowledgeService
from app.modules.messages.models import MessageRole
from app.modules.orders.services import OrderService
from app.modules.pages.models import Pages
from app.modules.pages.services import PagesService
from app.modules.products.services import ProductService
from app.modules.test_chat.schemas import (
    TestChatMessage,
    TestChatResponse,
    TestChatStep,
)


def to_steps(new_messages: list[BaseMessage]) -> list[TestChatStep]:
    # pair each tool call the model made with the result it got back
    results = {
        m.tool_call_id: m.content for m in new_messages if isinstance(m, ToolMessage)
    }
    steps = []
    for m in new_messages:
        if isinstance(m, AIMessage):
            for call in m.tool_calls:
                raw = results.get(call["id"] or "", "")
                try:
                    result = json.loads(raw) if isinstance(raw, str) else raw
                except json.JSONDecodeError:
                    result = raw
                steps.append(
                    TestChatStep(tool=call["name"], args=call["args"], result=result)
                )
    return steps


class TestChatService:
    def __init__(
        self,
        session: AsyncSession,
        pages_service: PagesService,
        product_service: ProductService,
        order_service: OrderService,
        knowledge_service: KnowledgeService,
    ):
        self.session = session
        self.pages_service = pages_service
        self.product_service = product_service
        self.order_service = order_service
        self.knowledge_service = knowledge_service

    async def reply(
        self, page_id: uuid.UUID, chat: list[TestChatMessage]
    ) -> TestChatResponse:
        progress = await self.pages_service.setup_progress(page_id)
        if not progress.ready:
            raise BadRequestError(
                "Finish the setup checklist before testing the assistant"
            )
        page = await self.pages_service.pages_repo.get_page_by_id(page_id)
        assert page is not None  # setup_progress already checked it

        messages: list[BaseMessage] = [
            SystemMessage(content=build_system_prompt(page.name)),
            *(
                HumanMessage(content=m.content)
                if m.role == MessageRole.USER
                else AIMessage(content=m.content)
                for m in chat
            ),
        ]
        start = len(messages)

        # dry run: the tools really run (stock, prices, the discount floor, orders),
        # then everything they wrote is rolled back. Nothing is sent to Messenger.
        dry_run = await self.session.begin_nested()
        try:
            customer = Customer(
                page_id=page.id, psid=f"test-chat-{uuid.uuid4()}", name="Test customer"
            )
            self.session.add(customer)
            await self.session.flush()
            ctx = ToolContext(
                session=self.session,
                page=page,
                customer=customer,
                product_service=self.product_service,
                order_service=self.order_service,
                knowledge_service=self.knowledge_service,
            )
            reply = await run_agent(messages, ctx)
        finally:
            await dry_run.rollback()

        # a statement, not page.tested_at = ...: the rollback expired the loaded page
        await self.session.execute(
            update(Pages).where(Pages.id == page_id).values(tested_at=datetime.now(UTC))
        )
        return TestChatResponse(reply=reply, steps=to_steps(messages[start:]))
