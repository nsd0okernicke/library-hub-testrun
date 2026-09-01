"""Unit tests for the CheckBookAvailability use case (CAT-2), with a fake repository."""

from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from catalog.application.check_book_availability import Availability, CheckBookAvailability
from catalog.application.get_book import BookNotFound
from catalog.domain.book import Book
from catalog.domain.isbn import Isbn13
from tests.unit.catalog.infrastructure.fakes import InMemoryBookRepository as FakeRepository


def _book(isbn: str = "978-3-16-148410-0", stock: int = 7) -> Book:
    """A well-formed book for repository seeding."""
    return Book(
        isbn=Isbn13(isbn),
        title="The Hobbit",
        author="J.R.R. Tolkien",
        genre="Fantasy",
        stock=stock,
    )


@pytest.mark.asyncio
async def test_returns_availability_for_known_book() -> None:
    repo = FakeRepository()
    await repo.save(_book(stock=7))
    result = await CheckBookAvailability(repo)("9783161484100")
    assert result.isbn.digits == "9783161484100"
    assert result.available_count == 7


@pytest.mark.asyncio
async def test_zero_stock_is_a_success_with_zero_count() -> None:
    repo = FakeRepository()
    await repo.save(_book(stock=0))
    result = await CheckBookAvailability(repo)("9783161484100")
    assert result.available_count == 0


@pytest.mark.asyncio
async def test_hyphenated_path_isbn_matches_unhyphenated_book() -> None:
    repo = FakeRepository()
    await repo.save(_book(stock=3))
    result = await CheckBookAvailability(repo)("978-3-16-148410-0")
    assert result.isbn.digits == "9783161484100"
    assert result.available_count == 3


@pytest.mark.asyncio
async def test_known_isbn_missing_from_catalog_raises_book_not_found() -> None:
    repo = FakeRepository()
    with pytest.raises(BookNotFound):
        await CheckBookAvailability(repo)("978-3-16-148412-4")


@pytest.mark.asyncio
async def test_invalid_isbn_raises_book_not_found() -> None:
    repo = FakeRepository()
    await repo.save(_book())
    for bad in ("12345", "978-3-16-148410-1", "978-3-16-148410"):
        with pytest.raises(BookNotFound):
            await CheckBookAvailability(repo)(bad)


def test_availability_is_immutable() -> None:
    result = Availability(isbn=Isbn13("978-3-16-148410-0"), available_count=1)
    with pytest.raises(FrozenInstanceError):
        result.available_count = 2  # type: ignore[misc]  # deliberate: must raise at runtime
