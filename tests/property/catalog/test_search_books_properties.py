"""Property tests for the SearchBooks use case (CAT-1 invariants)."""

from __future__ import annotations

import string

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from catalog.application.search_books import InvalidSearchQuery, SearchBooks
from catalog.domain.book import Book
from catalog.domain.isbn import Isbn13
from tests.unit.catalog.infrastructure.fakes import InMemoryBookRepository

word = st.text(alphabet=string.ascii_letters, min_size=1, max_size=8)
title = st.text(alphabet=string.ascii_letters + string.digits, min_size=1, max_size=20).map(
    lambda s: f"{s} title"
)
author = st.text(alphabet=string.ascii_letters + string.digits, min_size=1, max_size=20).map(
    lambda s: f"{s} author"
)
genre = st.text(alphabet=string.ascii_letters + string.digits, min_size=1, max_size=12).map(
    lambda s: f"{s} genre"
)

isbn_digits = st.text(alphabet=string.digits, min_size=6, max_size=6).map(lambda s: "978316" + s)


def check_digit(first_12: str) -> str:
    """Compute the ISBN-13 check digit for a 12-digit prefix."""
    total = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(first_12))
    return str((10 - total % 10) % 10)


book_st = st.builds(
    Book,
    isbn=isbn_digits.map(lambda p: p + check_digit(p)).map(Isbn13),
    title=title,
    author=author,
    genre=genre,
    stock=st.integers(min_value=0, max_value=50),
)


def _seed(repo: InMemoryBookRepository, books: list[Book]) -> None:
    for book in books:
        repo._books[book.isbn.digits] = book


class TestSearchBooksProperties:
    @given(
        books=st.lists(book_st, max_size=20, unique_by=lambda b: b.isbn.digits),
        page=st.integers(min_value=1, max_value=10),
        page_size=st.integers(min_value=1, max_value=100),
    )
    @settings(max_examples=100)
    async def test_total_is_independent_of_pagination(
        self, books: list[Book], page: int, page_size: int
    ) -> None:
        repo = InMemoryBookRepository()
        _seed(repo, books)
        use_case = SearchBooks(repo)
        paged = await use_case(page=page, page_size=page_size)
        full = await use_case(page=1, page_size=100)
        assert paged.total == full.total
        assert len(paged.entries) <= page_size

    @given(
        books=st.lists(book_st, max_size=20, unique_by=lambda b: b.isbn.digits),
        page=st.integers(min_value=1, max_value=10),
        page_size=st.integers(min_value=1, max_value=100),
    )
    @settings(max_examples=100)
    async def test_pages_are_slices_of_the_title_ascending_match_set(
        self, books: list[Book], page: int, page_size: int
    ) -> None:
        repo = InMemoryBookRepository()
        _seed(repo, books)
        use_case = SearchBooks(repo)
        expected = sorted((b for b in books), key=lambda b: b.title)
        start = (page - 1) * page_size
        result = await use_case(page=page, page_size=page_size)
        assert [b.title for b in result.entries] == [
            b.title for b in expected[start : start + page_size]
        ]

    @given(
        books=st.lists(book_st, max_size=20, unique_by=lambda b: b.isbn.digits),
        term=st.text(alphabet=string.ascii_letters, min_size=1, max_size=6),
    )
    @settings(max_examples=100)
    async def test_filters_are_case_insensitive(self, books: list[Book], term: str) -> None:
        repo = InMemoryBookRepository()
        _seed(repo, books)
        use_case = SearchBooks(repo)
        original = await use_case(title=term)
        flipped = await use_case(title=term.swapcase())
        assert original.total == flipped.total

    @given(page=st.integers(max_value=0), page_size=st.integers(min_value=1, max_value=100))
    @settings(max_examples=50)
    async def test_invalid_page_is_rejected(self, page: int, page_size: int) -> None:
        repo = InMemoryBookRepository()
        with pytest.raises(InvalidSearchQuery):
            await SearchBooks(repo)(page=page, page_size=page_size)

    @given(page_size=st.one_of(st.integers(max_value=0), st.integers(min_value=101)))
    @settings(max_examples=50)
    async def test_invalid_page_size_is_rejected(self, page_size: int) -> None:
        repo = InMemoryBookRepository()
        with pytest.raises(InvalidSearchQuery):
            await SearchBooks(repo)(page=1, page_size=page_size)
