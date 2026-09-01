"""GetBook use case (CAT-5): look up a single book by ISBN.

The path value is treated exactly like any other ISBN input: hyphens are
accepted and stripped. A value that is not a valid ISBN-13, or a valid
ISBN with no matching book, both surface as :class:`BookNotFound` (HTTP 404).
"""

from __future__ import annotations

from catalog.domain.book import Book
from catalog.domain.isbn import InvalidIsbn, Isbn13
from catalog.domain.ports import BookRepository


class BookNotFound(ValueError):
    """Raised when no book matches the requested ISBN (HTTP 404)."""


class GetBook:
    """Look up a book by ISBN through the :class:`BookRepository` port."""

    def __init__(self, repository: BookRepository) -> None:
        """Bind the use case to its repository port."""
        self._repository = repository

    async def __call__(self, isbn: str) -> Book:
        """Return the book for ``isbn`` or raise :class:`BookNotFound`.

        Raises :class:`BookNotFound` when ``isbn`` is not a valid
        ISBN-13 or when no book with that ISBN exists.
        """
        try:
            normalized = Isbn13(isbn)
        except InvalidIsbn as exc:
            raise BookNotFound(f"unknown isbn {isbn}") from exc

        book = await self._repository.find_by_isbn(normalized)
        if book is None:
            raise BookNotFound(f"unknown isbn {normalized.digits}")
        return book
