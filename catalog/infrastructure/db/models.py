"""SQLAlchemy ORM models for the catalog database (books, processed_loan_returns)."""

from __future__ import annotations

from sqlalchemy import BigInteger, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Declarative base for catalog ORM models."""


class BookORM(Base):
    """ORM model for the ``books`` table.

    Stock is stored on the same row (the ``book_stock`` concern is the
    available copy count per ISBN, which is 1:1 with a book).
    """

    __tablename__ = "books"

    isbn: Mapped[str] = mapped_column(String(13), primary_key=True)
    title: Mapped[str] = mapped_column(String(500))
    author: Mapped[str] = mapped_column(String(500))
    genre: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    stock: Mapped[int] = mapped_column(BigInteger, default=0)


class ProcessedLoanReturnORM(Base):
    """ORM model for the ``processed_loan_returns`` table.

    One row per loan_id whose BookReturned event was applied, providing
    at-most-once semantics for redelivered events (CAT-4).
    """

    __tablename__ = "processed_loan_returns"

    loan_id: Mapped[str] = mapped_column(String(255), primary_key=True)
