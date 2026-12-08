import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.customers.models import Customer
from app.modules.messages.models import Message, MessageRole


class MessageRepository:
    def __init__(self, session: AsyncSession):
        self.db_session = session

    async def create_message(
        self,
        customer_id: uuid.UUID,
        role: MessageRole,
        content: str,
        mid: str | None = None,
    ) -> Message:
        message = Message(customer_id=customer_id, role=role, content=content, mid=mid)
        self.db_session.add(message)
        await self.db_session.flush()
        return message

    async def message_exists(self, mid: str) -> bool:
        stmt = select(Message.id).where(Message.mid == mid)
        result = await self.db_session.execute(stmt)
        return result.scalar_one_or_none() is not None

    # last `limit` messages (optionally only those after `since`), oldest first,
    # ready to send to the model as history
    async def get_recent_messages(
        self, customer_id: uuid.UUID, limit: int = 20, since: datetime | None = None
    ) -> list[Message]:
        stmt = select(Message).where(Message.customer_id == customer_id)
        if since is not None:
            stmt = stmt.where(Message.created_at >= since)
        stmt = stmt.order_by(Message.created_at.desc()).limit(limit)
        result = await self.db_session.execute(stmt)
        return list(reversed(result.scalars().all()))

    async def count_customers_answered(self, page_id: uuid.UUID, since: datetime) -> int:
        stmt = (
            select(func.count(func.distinct(Message.customer_id)))
            .join(Customer, Customer.id == Message.customer_id)
            .where(
                Customer.page_id == page_id,
                Message.role == MessageRole.MODEL,
                Message.created_at >= since,
            )
        )
        return await self.db_session.scalar(stmt) or 0
