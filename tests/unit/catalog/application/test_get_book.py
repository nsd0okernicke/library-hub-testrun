"""Unit tests for the GetBook use case (CAT-5), with a fake repository."""

from __future__ import annotations

import pytest

from catalog.application.get_book import BookNotFound, GetBook
from catalog.domain.book import Book
from catalog.domain.isbn import Isbn13
from tests.unit.catalog.infrastructure.fakes import InMemoryBookRepository as FakeRepository


def _book(isbn: str = "978-3-16-148410-0", stock: int = 5) -> Book:
    """A well-formed book for repository seeding."""
    return Book(
        isbn=Isbn13(isbn),
        title="The Hobbit",
        author="J.R.R. Tolkien",
        genre="Fantasy",
        description="An epic quest",
        stock=stock,
    )


@pytest.mark.asyncio
async def test_returns_book_with_full_metadata() -> None:
    repo = FakeRepository()
    await repo.save(_book())
    result = await GetBook(repo)("9783161484100")
    assert result.title == "The Hobbit"
    assert result.author == "J.R.R. Tolkien"
    assert result.genre == "Fantasy"
    assert result.description == "An epic quest"
    assert result.stock == 5


@pytest.mark.asyncio
async def test_hyphenated_path_isbn_matches_unhyphenated_book() -> None:
    repo = FakeRepository()
    await repo.save(_book())
    result = await GetBook(repo)("978-3-16-148410-0")
    assert result.isbn.digits == "9783161484100"


@pytest.mark.asyncio
async def test_unknown_isbn_raises_book_not_found() -> None:
    repo = FakeRepository()
    with pytest.raises(BookNotFound):
        await GetBook(repo)("9780134685991")


@pytest.mark.asyncio
async def test_invalid_isbn_raises_book_not_found() -> None:
    repo = FakeRepository()
    await repo.save(_book())
    for bad in ("12345", "9783161484101", "978316148410"):
        with pytest.raises(BookNotFound):
            await GetBook(repo)(bad)
