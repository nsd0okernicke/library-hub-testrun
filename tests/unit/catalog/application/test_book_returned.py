"""Unit tests for the BookReturned use case (CAT-4), with fake ports.

A BookReturned event carries the returned book's ISBN and the loan_id of
the loan that was returned. Applied events increase the book's stock by
exactly one; events with an invalid ISBN, an unknown ISBN, or an
already-processed loan_id are ignored (acknowledged, no side effects).
"""

from __future__ import annotations

import pytest

from catalog.application.book_returned import BookReturned, ReturnStatus
from catalog.domain.book import Book
from catalog.domain.isbn import Isbn13
from tests.unit.catalog.infrastructure.fakes import (
    InMemoryBookRepository as FakeRepository,
)
from tests.unit.catalog.infrastructure.fakes import (
    InMemoryProcessedLoanIdRepository as FakeLoanIds,
)


def _book(isbn: str = "978-3-16-148410-0", stock: int = 0) -> Book:
    """A well-formed book for repository seeding."""
    return Book(
        isbn=Isbn13(isbn),
        title="Dune",
        author="Frank Herbert",
        genre="Science Fiction",
        stock=stock,
    )


async def _stock(repo: FakeRepository, isbn: str = "9783161484100") -> int:
    found = await repo.find_by_isbn(Isbn13(isbn))
    assert found is not None
    return found.stock


@pytest.mark.asyncio
async def test_valid_event_applied_and_stock_increments_by_one() -> None:
    repo, loan_ids = FakeRepository(), FakeLoanIds()
    await repo.save(_book(stock=0))
    result = await BookReturned(repo, loan_ids)("978-3-16-148410-0", "loan-r-1")
    assert result is ReturnStatus.APPLIED
    assert await _stock(repo) == 1
    assert await loan_ids.has_processed("loan-r-1")


@pytest.mark.asyncio
async def test_applied_stock_builds_on_existing_stock() -> None:
    repo, loan_ids = FakeRepository(), FakeLoanIds()
    await repo.save(_book(stock=9))
    await BookReturned(repo, loan_ids)("9783161484100", "loan-r-3")
    assert await _stock(repo) == 10


@pytest.mark.asyncio
async def test_unhyphenated_event_isbn_matches_hyphenated_catalog_entry() -> None:
    repo, loan_ids = FakeRepository(), FakeLoanIds()
    await repo.save(_book(stock=2))
    result = await BookReturned(repo, loan_ids)("9783161484100", "loan-r-6")
    assert result is ReturnStatus.APPLIED
    assert await _stock(repo) == 3


@pytest.mark.asyncio
async def test_different_loans_of_same_book_increase_stock_once_each() -> None:
    repo, loan_ids = FakeRepository(), FakeLoanIds()
    await repo.save(_book(stock=0))
    await BookReturned(repo, loan_ids)("978-3-16-148410-0", "loan-r-4")
    await BookReturned(repo, loan_ids)("978-3-16-148410-0", "loan-r-5")
    assert await _stock(repo) == 2


@pytest.mark.asyncio
async def test_second_delivery_of_same_loan_id_is_ignored() -> None:
    repo, loan_ids = FakeRepository(), FakeLoanIds()
    await repo.save(_book(stock=1))
    first = await BookReturned(repo, loan_ids)("978-3-16-148410-0", "loan-r-7")
    second = await BookReturned(repo, loan_ids)("978-3-16-148410-0", "loan-r-7")
    assert first is ReturnStatus.APPLIED
    assert second is ReturnStatus.IGNORED_ALREADY_PROCESSED
    assert await _stock(repo) == 2


@pytest.mark.asyncio
async def test_invalid_isbn_is_ignored_without_side_effects() -> None:
    repo, loan_ids = FakeRepository(), FakeLoanIds()
    await repo.save(_book(stock=4))
    result = await BookReturned(repo, loan_ids)("12345", "loan-r-9")
    assert result is ReturnStatus.IGNORED_INVALID_ISBN
    assert await _stock(repo) == 4
    assert not await loan_ids.has_processed("loan-r-9")


@pytest.mark.asyncio
async def test_unknown_isbn_is_ignored_without_side_effects() -> None:
    repo, loan_ids = FakeRepository(), FakeLoanIds()
    await repo.save(_book(stock=4))
    result = await BookReturned(repo, loan_ids)("978-3-16-148412-4", "loan-r-8")
    assert result is ReturnStatus.IGNORED_UNKNOWN_BOOK
    assert await _stock(repo) == 4
    assert not await loan_ids.has_processed("loan-r-8")


@pytest.mark.asyncio
async def test_events_after_ignored_event_still_process() -> None:
    repo, loan_ids = FakeRepository(), FakeLoanIds()
    await repo.save(_book(stock=0))
    assert await BookReturned(repo, loan_ids)("12345", "loan-r-10") is (
        ReturnStatus.IGNORED_INVALID_ISBN
    )
    assert await BookReturned(repo, loan_ids)("978-3-16-148410-0", "loan-r-11") is (
        ReturnStatus.APPLIED
    )
    assert await _stock(repo) == 1


@pytest.mark.asyncio
async def test_loan_id_of_ignored_event_can_still_be_applied() -> None:
    """An ignored event is not 'processed', so the same loan_id counts later."""
    repo, loan_ids = FakeRepository(), FakeLoanIds()
    await repo.save(_book(stock=0))
    assert await BookReturned(repo, loan_ids)("978-3-16-148412-4", "loan-x") is (
        ReturnStatus.IGNORED_UNKNOWN_BOOK
    )
    await repo.save(_book(stock=5))
    assert await BookReturned(repo, loan_ids)("978-3-16-148410-0", "loan-x") is (
        ReturnStatus.APPLIED
    )
    assert await _stock(repo) == 6
