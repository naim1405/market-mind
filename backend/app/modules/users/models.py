import uuid
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import true
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import Boolean, String

from app.db.base import Base, TimeStampMixin, str_enum

if TYPE_CHECKING:
    from app.modules.pages.models import Pages

class UserRole(StrEnum):
    PLATFORM_ADMIN = "platform_admin"  # the Market Mind team
    SHOP_OWNER = "shop_owner"  # registers, connects pages, runs a shop
    # customers aren't users: they live in `customers`, per page, keyed by Messenger id


class User(Base, TimeStampMixin):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=True)
    # null for accounts created before email/password login
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    role: Mapped[UserRole] = mapped_column(
        str_enum(UserRole),
        nullable=False,
        default=UserRole.SHOP_OWNER,
        server_default=UserRole.SHOP_OWNER.value,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=true())
    facebook_id: Mapped[str] = mapped_column(
        String(255), unique=True, index=True, nullable=True
    )
    pages: Mapped[list["Pages"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
