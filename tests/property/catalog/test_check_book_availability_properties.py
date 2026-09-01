"""Property tests for the CheckBookAvailability use case (CAT-2 invariants)."""

from __future__ import annotations

import string

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from catalog.application.check_book_availability import CheckBookAvailability
from catalog.application.get_book import BookNotFound
from catalog.domain.book import Book
from catalog.domain.isbn import Isbn13
from tests.unit.catalog.infrastructure.fakes import InMemoryBookRepository as DictRepository


def check_digit(first_12: str) -> str:
    """Compute the ISBN-13 check digit for a 12-digit prefix."""
    total = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(first_12))
    return str((10 - total % 10) % 10)


digits12 = st.text(alphabet=string.digits, min_size=12, max_size=12)
dash_positions = st.lists(st.integers(0, 12), max_size=4)
stocks = st.integers(min_value=0, max_value=10**6)


def _hyphenate(raw: str, positions: list[int]) -> str:
    """Insert hyphens at the given positions of ``raw``."""
    chars = list(raw)
    for pos in sorted(set(positions)):
        chars.insert(pos, "-")
    return "".join(chars)


def _book(isbn: str, stock: int) -> Book:
    """A well-formed book for seeding."""
    return Book(
        isbn=Isbn13(isbn),
        title="T",
        author="A",
        genre="G",
        stock=stock,
    )


class TestCheckBookAvailabilityProperties:
    @given(prefix=digits12, dashes=dash_positions, stock=stocks)
    @settings(max_examples=100)
    async def test_any_hyphenation_reports_the_same_availability(
        self, prefix: str, dashes: list[int], stock: int
    ) -> None:
        digits = prefix + check_digit(prefix)
        repo = DictRepository()
        await repo.save(_book(digits, stock))
        result = await CheckBookAvailability(repo)(_hyphenate(digits, dashes))
        assert result.isbn.digits == digits
        assert result.available_count == stock

    @given(prefix=digits12, stock=stocks)
    @settings(max_examples=100)
    async def test_availability_equals_current_stock(self, prefix: str, stock: int) -> None:
        digits = prefix + check_digit(prefix)
        repo = DictRepository()
        await repo.save(_book(digits, stock))
        result = await CheckBookAvailability(repo)(digits)
        assert result.available_count == stock

    @given(prefix=digits12)
    @settings(max_examples=100)
    async def test_bad_check_digit_is_treated_as_404(self, prefix: str) -> None:
        wrong = str((int(prefix[-1]) + 1) % 10)
        bad = prefix[:-1] + wrong
        repo = DictRepository()
        await repo.save(_book(prefix + check_digit(prefix), 3))
        with pytest.raises(BookNotFound):
            await CheckBookAvailability(repo)(bad)

    @given(st.text(alphabet=string.ascii_letters + string.digits, min_size=1, max_size=20))
    @settings(max_examples=100)
    async def test_non_isbn_input_is_treated_as_404(self, raw: str) -> None:
        repo = DictRepository()
        with pytest.raises(BookNotFound):
            await CheckBookAvailability(repo)(raw)
