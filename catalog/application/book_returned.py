"""BookReturned event use case (CAT-4): increase stock when a book is returned.

The catalog service consumes ``BookReturned`` events (ISBN plus the
``loan_id`` of the returned loan). An event is *applied* only when its
ISBN is a valid ISBN-13 matching a book in the catalog and its loan_id
has not been applied before; applying increases the book's stock by
exactly one. Everything else is *ignored*: acknowledged, no stock change,
no recorded loan_id, and no effect on the processing of later events.
"""

from __future__ import annotations

from enum import Enum

from catalog.domain.isbn import InvalidIsbn, Isbn13
from catalog.domain.ports import BookRepository, ProcessedLoanIdRepository


class ReturnStatus(Enum):
    """The outcome of delivering one BookReturned event."""

    APPLIED = "applied"
    IGNORED_INVALID_ISBN = "ignored_invalid_isbn"
    IGNORED_UNKNOWN_BOOK = "ignored_unknown_book"
    IGNORED_ALREADY_PROCESSED = "ignored_already_processed"


class BookReturned:
    """Apply a BookReturned event to the catalog.

    The ISBN in the event is matched against the catalog after
    normalization, so a hyphenated and an unhyphenated form of the same
    13-digit ISBN refer to the same book. Each loan_id is applied at most
    once; a second delivery of an already-applied loan_id is ignored.
    """

    def __init__(self, repository: BookRepository, loan_ids: ProcessedLoanIdRepository) -> None:
        """Bind the use case to its repository ports."""
        self._repository = repository
        self._loan_ids = loan_ids

    async def __call__(self, isbn: str, loan_id: str) -> ReturnStatus:
        """Process one BookReturned event and return its outcome.

        Never raises for well-typed input: invalid or unknown ISBNs and
        duplicate loan_ids are reported through the returned
        :class:`ReturnStatus` instead of an exception, so a broker
        consumer can acknowledge every event.
        """
        try:
            normalized = Isbn13(isbn)
        except InvalidIsbn:
            return ReturnStatus.IGNORED_INVALID_ISBN

        book = await self._repository.find_by_isbn(normalized)
        if book is None:
            return ReturnStatus.IGNORED_UNKNOWN_BOOK

        if await self._loan_ids.has_processed(loan_id):
            return ReturnStatus.IGNORED_ALREADY_PROCESSED

        book.stock += 1
        await self._repository.save(book)
        await self._loan_ids.mark_processed(loan_id)
        return ReturnStatus.APPLIED
