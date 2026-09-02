"""Shared in-memory BookRepository test double for catalog unit tests.

Implements the port's documented search semantics (case-insensitive
substring filters combined with AND, title-ascending order, slicing for
pagination, total across all pages) so use-case and API-layer tests can
run without a database.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import httpx

from catalog.domain.book import Book
from catalog.domain.isbn import Isbn13
from catalog.domain.ports import BookRepository, ProcessedLoanIdRepository


class InMemoryBookRepository(BookRepository):
    """In-memory BookRepository for unit tests."""

    def __init__(self) -> None:
        self._books: dict[str, Book] = {}

    async def save(self, book: Book) -> None:
        self._books[book.isbn.digits] = book

    async def find_by_isbn(self, isbn: Isbn13) -> Book | None:
        return self._books.get(isbn.digits)

    async def count(self) -> int:
        return len(self._books)

    async def search(
        self,
        title: str | None,
        author: str | None,
        genre: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[Book], int]:
        def matches(book: Book) -> bool:
            return all(
                term is None or term.lower() in value.lower()
                for value, term in (
                    (book.title, title),
                    (book.author, author),
                    (book.genre, genre),
                )
            )

        matched = sorted(
            (book for book in self._books.values() if matches(book)), key=lambda b: b.title
        )
        start = (page - 1) * page_size
        return matched[start : start + page_size], len(matched)


class InMemoryProcessedLoanIdRepository(ProcessedLoanIdRepository):
    """In-memory ProcessedLoanIdRepository for unit tests."""

    def __init__(self) -> None:
        self._processed: set[str] = set()

    async def has_processed(self, loan_id: str) -> bool:
        return loan_id in self._processed

    async def mark_processed(self, loan_id: str) -> None:
        self._processed.add(loan_id)


@dataclass
class ApiContext:
    """Holds the API test client and its backing fake repository for one test."""

    client: httpx.AsyncClient
    repo: InMemoryBookRepository = field(repr=False)
