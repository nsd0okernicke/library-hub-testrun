"""Unit tests for the SearchBooks use case (CAT-1), with a fake repository."""

from __future__ import annotations

import dataclasses

import pytest

from catalog.application.search_books import InvalidSearchQuery, SearchBooks, SearchPage
from catalog.domain.book import Book
from catalog.domain.isbn import Isbn13
from tests.unit.catalog.infrastructure.fakes import InMemoryBookRepository as FakeRepository


def _seed(repo: FakeRepository) -> None:
    """Seed the shared fake with the four catalog books."""
    for isbn, title, author, genre, stock in (
        ("978-3-16-148410-0", "Dune", "Frank Herbert", "Science Fiction", 7),
        ("978-3-16-148411-7", "Emma", "Jane Austen", "Novel", 1),
        ("978-3-16-148412-4", "Sapiens", "Y. N. Harari", "Non-fiction", 4),
        ("978-3-16-148413-1", "The Hobbit", "J.R.R. Tolkien", "Fantasy", 5),
    ):
        repo._books[Isbn13(isbn).digits] = Book(
            isbn=Isbn13(isbn), title=title, author=author, genre=genre, stock=stock
        )


@pytest.mark.asyncio
async def test_defaults_to_page_1_and_page_size_20() -> None:
    repo = FakeRepository()
    _seed(repo)
    result = await SearchBooks(repo)()
    assert result.page == 1
    assert result.page_size == 20
    assert result.total == 4
    assert [b.title for b in result.entries] == ["Dune", "Emma", "Sapiens", "The Hobbit"]


@pytest.mark.asyncio
async def test_filters_are_forwarded_to_the_repository() -> None:
    repo = FakeRepository()
    _seed(repo)
    result = await SearchBooks(repo)(title="Dune", author="Herbert", genre="Science Fiction")
    assert result.total == 1
    assert [b.title for b in result.entries] == ["Dune"]


@pytest.mark.asyncio
async def test_empty_filters_are_treated_as_absent() -> None:
    repo = FakeRepository()
    _seed(repo)
    result = await SearchBooks(repo)(title="", author="   ")
    assert result.total == 4
    assert [b.title for b in result.entries] == ["Dune", "Emma", "Sapiens", "The Hobbit"]


@pytest.mark.asyncio
async def test_explicit_page_and_page_size_are_used() -> None:
    repo = FakeRepository()
    _seed(repo)
    result = await SearchBooks(repo)(page=2, page_size=2)
    assert result.page == 2
    assert result.page_size == 2
    assert result.total == 4
    assert [b.title for b in result.entries] == ["Sapiens", "The Hobbit"]


@pytest.mark.asyncio
async def test_total_counts_all_matches_regardless_of_pagination() -> None:
    repo = FakeRepository()
    _seed(repo)
    result = await SearchBooks(repo)(genre="Fiction", page=1, page_size=1)
    assert result.total == 2  # Dune (Science) + Sapiens (Non-)
    assert [b.title for b in result.entries] == ["Dune"]


@pytest.mark.asyncio
async def test_page_beyond_last_match_returns_empty_entries_with_full_total() -> None:
    repo = FakeRepository()
    _seed(repo)
    result = await SearchBooks(repo)(page=3, page_size=2)
    assert result.entries == ()
    assert result.total == 4


@pytest.mark.asyncio
async def test_max_page_size_of_100_is_accepted() -> None:
    repo = FakeRepository()
    _seed(repo)
    result = await SearchBooks(repo)(page=1, page_size=100)
    assert result.page_size == 100
    assert result.total == 4


@pytest.mark.parametrize(
    ("page", "page_size"),
    [(0, 10), (-1, 10), (1, 0), (1, -5), (1, 101), (1, 1000)],
)
async def test_out_of_range_pagination_is_rejected(page: int, page_size: int) -> None:
    repo = FakeRepository()
    with pytest.raises(InvalidSearchQuery):
        await SearchBooks(repo)(page=page, page_size=page_size)


@pytest.mark.parametrize(
    ("page", "page_size"),
    [("1", 10), (1, 2.5), (True, 10), (1, False)],
)
async def test_non_integer_pagination_is_rejected(page: object, page_size: object) -> None:
    repo = FakeRepository()
    with pytest.raises(InvalidSearchQuery):
        await SearchBooks(repo)(page=page, page_size=page_size)  # type: ignore[arg-type]


def test_search_page_is_immutable() -> None:
    page = SearchPage(entries=(), total=0, page=1, page_size=20)
    with pytest.raises(dataclasses.FrozenInstanceError):
        page.page = 2


@pytest.mark.asyncio
async def test_entries_carry_full_metadata_and_stock() -> None:
    repo = FakeRepository()
    _seed(repo)
    result = await SearchBooks(repo)(title="Dune")
    entry = result.entries[0]
    assert entry.isbn.digits == "9783161484100"
    assert entry.author == "Frank Herbert"
    assert entry.genre == "Science Fiction"
    assert entry.stock == 7
