import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Numeric, String, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimeStampMixin

if TYPE_CHECKING:
    from app.modules.customers.models import Customer
    from app.modules.delivery.models import DeliveryRate
    from app.modules.knowledge.models import KnowledgeEntry
    from app.modules.orders.models import Order
    from app.modules.products.models import Product
    from app.modules.users.models import User

class Pages(Base, TimeStampMixin):
    __tablename__ = "pages"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    facebook_id: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    access_token: Mapped[str] = mapped_column(String, nullable=False)
    user: Mapped["User"] = relationship(back_populates="pages")
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    # the go-live switch: when off the webhook ignores customer messages
    assistant_enabled: Mapped[bool] = mapped_column(
        default=False, server_default=false(), nullable=False
    )
    # orders with an items subtotal at or above this ship free; null means never free
    free_delivery_min_total: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    # last time the owner tried the assistant in the test chat (a setup step)
    tested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    products: Mapped[list["Product"]] = relationship(
        back_populates="page", cascade="all, delete-orphan"
    )
    orders: Mapped[list["Order"]] = relationship(
        back_populates="page", cascade="all, delete-orphan"
    )
    customers: Mapped[list["Customer"]] = relationship(
        back_populates="page", cascade="all, delete-orphan"
    )
    knowledge_entries: Mapped[list["KnowledgeEntry"]] = relationship(
        back_populates="page", cascade="all, delete-orphan"
    )
    delivery_rates: Mapped[list["DeliveryRate"]] = relationship(
        back_populates="page", cascade="all, delete-orphan"
    )
