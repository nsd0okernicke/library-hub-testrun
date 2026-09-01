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
