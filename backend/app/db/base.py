from enum import StrEnum

from sqlalchemy import Enum, func
from sqlalchemy.orm import DeclarativeBase, mapped_column
from sqlalchemy.types import DateTime


class Base(DeclarativeBase):
    pass


def str_enum(enum: type[StrEnum]) -> Enum:
    # varchar + check constraint instead of a native pg enum, so adding values needs no ALTER TYPE
    return Enum(
        enum,
        native_enum=False,
        length=30,
        values_callable=lambda e: [m.value for m in e],
    )


class TimeStampMixin:
    """A mixin that adds created_at and updated_at columns to a model."""

    created_at = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(),)

