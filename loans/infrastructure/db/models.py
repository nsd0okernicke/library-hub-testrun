"""SQLAlchemy ORM models for the loan service database (users)."""

from __future__ import annotations

from sqlalchemy import String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Declarative base for loan service ORM models."""


class UserORM(Base):
    """ORM model for the ``users`` table.

    ``email_key`` is the lower-cased email used for the case-insensitive
    uniqueness rule (LOAN-0); the original email keeps the letter case
    the user gave.
    """

    __tablename__ = "users"

    user_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(320))
    email_key: Mapped[str] = mapped_column(String(320), unique=True, index=True)
