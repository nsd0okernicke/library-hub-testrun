"""Port interfaces for the catalog bounded context (pure domain)."""

from __future__ import annotations

from abc import ABC, abstractmethod

from catalog.domain.book import Book
from catalog.domain.isbn import Isbn13


class BookRepository(ABC):
    """Port for persisting and querying books."""

    @abstractmethod
    async def save(self, book: Book) -> None:
        """Persist a book (upsert by ISBN)."""

    @abstractmethod
    async def find_by_isbn(self, isbn: Isbn13) -> Book | None:
        """Return the book with this ISBN, or None if it does not exist."""

    @abstractmethod
    async def count(self) -> int:
        """Return the total number of books in the catalog."""

    @abstractmethod
    async def search(
        self,
        title: str | None,
        author: str | None,
        genre: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[Book], int]:
        """Return one page of books matching the given filters.

        Each non-None filter is a case-insensitive substring match on the
        corresponding field; several filters combine with AND. Entries are
        ordered by title ascending (case-sensitive). The second element is
        the total number of matching books across all pages, independent of
        ``page``/``page_size``.
        """


class ProcessedLoanIdRepository(ABC):
    """Port for remembering which loan returns have already been applied.

    A ``loan_id`` is recorded only when a return was actually applied to a
    book, so an ignored event never makes its loan_id count as processed.
    """

    @abstractmethod
    async def has_processed(self, loan_id: str) -> bool:
        """Return True if a return with this loan_id was already applied."""

    @abstractmethod
    async def mark_processed(self, loan_id: str) -> None:
        """Record that a return with this loan_id has been applied."""
