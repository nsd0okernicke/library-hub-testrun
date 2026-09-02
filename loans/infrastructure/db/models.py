"""SQLAlchemy ORM models for the loan service database (users, loans)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, String, func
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


class LoanORM(Base):
    """ORM model for the ``loans`` table (LOAN-1).

    ``status`` stores the :class:`~loans.domain.loan.LoanStatus` value and
    ``due_date`` is only set once an ACTIVE reservation result arrives.
    ``created_at`` (LOAN-3) is the creation moment used to order the
    user-loan listing; it is fixed at insert and never updated on upsert.
    """

    __tablename__ = "loans"

    loan_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(64), index=True)
    isbn: Mapped[str] = mapped_column(String(32), index=True)
    status: Mapped[str] = mapped_column(String(16))
    due_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )
