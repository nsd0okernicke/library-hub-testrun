"""CheckBookAvailability use case (CAT-2): cheap stock check by ISBN.

The path value is treated exactly like any other ISBN input: hyphens are
accepted and stripped. A value that is not a valid ISBN-13, or a valid
ISBN with no matching book, both surface as :class:`BookNotFound` (HTTP
404). A book with zero available copies is a successful check with
``available_count`` 0.
"""

from __future__ import annotations

from dataclasses import dataclass

from catalog.application.get_book import BookNotFound
from catalog.domain.isbn import InvalidIsbn, Isbn13
from catalog.domain.ports import BookRepository


@dataclass(frozen=True)
class Availability:
    """The availability result: normalized ISBN plus the available count.

    This is the only data a successful check carries — no other book
    metadata crosses this use case's boundary.
    """

    isbn: Isbn13
    available_count: int


class CheckBookAvailability:
    """Check a book's current available stock by ISBN.

    Looks the book up through the :class:`BookRepository` port and returns
    an :class:`Availability` holding only the normalized ISBN and the
    book's current stock (the same value ``GET /books/{isbn}`` reports as
    ``stock``).
    """

    def __init__(self, repository: BookRepository) -> None:
        """Bind the use case to its repository port."""
        self._repository = repository

    async def __call__(self, isbn: str) -> Availability:
        """Return the availability for ``isbn`` or raise :class:`BookNotFound`.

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
        return Availability(isbn=normalized, available_count=book.stock)
