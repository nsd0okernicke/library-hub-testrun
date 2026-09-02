"""Unit tests for the AddStock use case (CAT-6), with a fake repository.

An administrator adds a number of copies to a book's stock directly. A
valid request increases the stock by exactly count; an invalid count
(0, negative, missing) or an invalid ISBN-13 is rejected without any
stock change (HTTP 400); a valid ISBN matching no book is rejected
without creating one (HTTP 404).
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from catalog.application.add_stock import AddStock, InvalidStockInput, StockResult
from catalog.application.get_book import BookNotFound
from catalog.domain.book import Book
from catalog.domain.isbn import Isbn13
from tests.unit.catalog.infrastructure.fakes import (
    InMemoryBookRepository as FakeRepository,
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
async def test_adding_copies_increases_stock_by_exactly_count() -> None:
    repo = FakeRepository()
    await repo.save(_book(stock=0))
    result = await AddStock(repo)("978-3-16-148410-0", 1)
    assert result.isbn.digits == "9783161484100"
    assert result.available_count == 1
    assert await _stock(repo) == 1


@pytest.mark.asyncio
async def test_added_copies_build_on_existing_stock() -> None:
    repo = FakeRepository()
    await repo.save(_book(stock=5))
    result = await AddStock(repo)("9783161484100", 2)
    assert result.available_count == 7
    assert await _stock(repo) == 7


@pytest.mark.asyncio
@pytest.mark.parametrize("count, after", [(1, 1), (2, 7), (10, 10), (3, 45)])
async def test_stock_outlines(count: int, after: int) -> None:
    repo = FakeRepository()
    await repo.save(_book(stock=after - count))
    result = await AddStock(repo)("9783161484100", count)
    assert result.available_count == after
    assert await _stock(repo) == after


@pytest.mark.asyncio
async def test_unhyphenated_isbn_matches_hyphenated_catalog_entry() -> None:
    repo = FakeRepository()
    await repo.save(_book(stock=2))
    result = await AddStock(repo)("9783161484100", 3)
    assert result.isbn.digits == "9783161484100"
    assert result.available_count == 5
    assert await _stock(repo) == 5


@pytest.mark.asyncio
@pytest.mark.parametrize("count", [0, -2, None, True, "3", 1.5])
async def test_invalid_count_is_rejected_without_stock_change(count: object) -> None:
    repo = FakeRepository()
    await repo.save(_book(stock=3))
    with pytest.raises(InvalidStockInput):
        await AddStock(repo)("978-3-16-148410-0", count)
    assert await _stock(repo) == 3


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "isbn",
    ["12345", "978-3-16-148410-1", "978-3-16-148410"],
)
async def test_invalid_isbn_is_rejected_without_stock_change(isbn: str) -> None:
    repo = FakeRepository()
    await repo.save(_book(stock=3))
    with pytest.raises(InvalidStockInput):
        await AddStock(repo)(isbn, 1)
    assert await _stock(repo) == 3


@pytest.mark.asyncio
async def test_unknown_valid_isbn_is_not_found_and_no_book_created() -> None:
    repo = FakeRepository()
    await repo.save(_book(stock=3))
    with pytest.raises(BookNotFound):
        await AddStock(repo)("978-3-16-148412-4", 2)
    assert await repo.find_by_isbn(Isbn13("978-3-16-148412-4")) is None
    assert await _stock(repo) == 3


def test_stock_result_is_immutable() -> None:
    result = StockResult(isbn=Isbn13("978-3-16-148410-0"), available_count=4)
    with pytest.raises(FrozenInstanceError):
        result.available_count = 5  # type: ignore[misc]  # deliberate: must raise at runtime
