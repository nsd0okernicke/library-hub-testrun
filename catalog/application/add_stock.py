"""AddStock use case (CAT-6): add copies to a book's stock manually.

An administrator adds a number of copies to a book's stock directly to
correct stock drift, register new acquisitions, or recover from a missed
BookReturned event. The ISBN is matched against the catalog after
normalization, so a hyphenated and an unhyphenated form of the same
13-digit ISBN refer to the same book.

A ``count`` must be an integer >= 1: a count of 0, a negative count, a
missing count, or a value that is not an integer is rejected with
:class:`InvalidStockInput` (HTTP 400). A path value that is not a valid
ISBN-13 is rejected the same way. A valid ISBN-13 matching no book is
rejected with :class:`BookNotFound` (HTTP 404) and no book is created.
Every rejected request changes no stock.
"""

from __future__ import annotations

from dataclasses import dataclass

from catalog.application.get_book import BookNotFound
from catalog.domain.isbn import InvalidIsbn, Isbn13
from catalog.domain.ports import BookRepository


class InvalidStockInput(ValueError):
    """Raised when the stock request is invalid (HTTP 400)."""


@dataclass(frozen=True)
class StockResult:
    """The outcome of a successful stock addition.

    Carries only what the operations endpoint reports back: the
    normalized 13-digit ISBN and the book's new stock count.
    """

    isbn: Isbn13
    available_count: int


class AddStock:
    """Add copies to a book's stock through the :class:`BookRepository` port.

    The use case is an internal operations surface: it performs no
    authentication of its own.
    """

    def __init__(self, repository: BookRepository) -> None:
        """Bind the use case to its repository port."""
        self._repository = repository

    async def __call__(self, isbn: str, count: object) -> StockResult:
        """Add ``count`` copies to the stock of the book with ``isbn``.

        Raises :class:`InvalidStockInput` when the count is not an
        integer >= 1 or the ISBN is not a valid ISBN-13, and
        :class:`BookNotFound` when no book with that ISBN exists. No
        stock is changed and no book is created in any rejected case.
        """
        if count is None or isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise InvalidStockInput("count must be an integer >= 1")

        try:
            normalized = Isbn13(isbn)
        except InvalidIsbn as exc:
            raise InvalidStockInput(f"invalid isbn {isbn}") from exc

        book = await self._repository.find_by_isbn(normalized)
        if book is None:
            raise BookNotFound(f"unknown isbn {normalized.digits}")

        book.stock += count
        await self._repository.save(book)
        return StockResult(isbn=normalized, available_count=book.stock)
