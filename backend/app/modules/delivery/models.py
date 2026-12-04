import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimeStampMixin, str_enum
from app.modules.orders.models import DeliveryZone

if TYPE_CHECKING:
    from app.modules.pages.models import Pages


# what a page charges, and how long it takes, to deliver to one zone
class DeliveryRate(Base, TimeStampMixin):
    __tablename__ = "delivery_rates"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    page_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("pages.id", ondelete="CASCADE"), index=True, nullable=False
    )
    page: Mapped["Pages"] = relationship(back_populates="delivery_rates")
    zone: Mapped[DeliveryZone] = mapped_column(str_enum(DeliveryZone), nullable=False)
    charge: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    # shown to customers as "min-max days"
    min_days: Mapped[int] = mapped_column(nullable=False)
    max_days: Mapped[int] = mapped_column(nullable=False)

    __table_args__ = (
        UniqueConstraint("page_id", "zone", name="uq_delivery_rates_page_zone"),
        CheckConstraint("charge >= 0", name="ck_delivery_rates_charge"),
        CheckConstraint(
            "0 <= min_days AND min_days <= max_days", name="ck_delivery_rates_days"
        ),
    )
