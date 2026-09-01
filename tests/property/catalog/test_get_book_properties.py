"""Property tests for the GetBook use case (CAT-5 invariants)."""

from __future__ import annotations

import string

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from catalog.application.get_book import BookNotFound, GetBook
from catalog.domain.book import Book
from catalog.domain.isbn import InvalidIsbn, Isbn13
from catalog.domain.ports import BookRepository


def check_digit(first_12: str) -> str:
    """Compute the ISBN-13 check digit for a 12-digit prefix."""
    total = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(first_12))
    return str((10 - total % 10) % 10)


digits12 = st.text(alphabet=string.digits, min_size=12, max_size=12)
dash_positions = st.lists(st.integers(0, 12), max_size=4)


class DictRepository(BookRepository):
    """Minimal in-memory repository for property tests."""

    def __init__(self) -> None:
        self._books: dict[str, Book] = {}

    async def save(self, book: Book) -> None:
        self._books[book.isbn.digits] = book

    async def find_by_isbn(self, isbn: Isbn13) -> Book | None:
        return self._books.get(isbn.digits)

    async def count(self) -> int:
        return len(self._books)


def _hyphenate(raw: str, positions: list[int]) -> str:
    """Insert hyphens at the given positions of ``raw``."""
    chars = list(raw)
    for pos in sorted(set(positions)):
        chars.insert(pos, "-")
    return "".join(chars)


def _book(isbn: str) -> Book:
    """A well-formed book for seeding."""
    return Book(
        isbn=Isbn13(isbn),
        title="T",
        author="A",
        genre="G",
        stock=1,
    )


class TestGetBookProperties:
    @given(prefix=digits12, dashes=dash_positions)
    @settings(max_examples=100)
    async def test_any_hyphenation_of_a_known_isbn_finds_the_book(
        self, prefix: str, dashes: list[int]
    ) -> None:
        digits = prefix + check_digit(prefix)
        repo = DictRepository()
        await repo.save(_book(digits))
        found = await GetBook(repo)(_hyphenate(digits, dashes))
        assert found.isbn.digits == digits

    @given(prefix=digits12, dashes=dash_positions)
    @settings(max_examples=100)
    async def test_lookup_is_idempotent(self, prefix: str, dashes: list[int]) -> None:
        digits = prefix + check_digit(prefix)
        repo = DictRepository()
        await repo.save(_book(digits))
        use_case = GetBook(repo)
        path = _hyphenate(digits, dashes)
        first = await use_case(path)
        second = await use_case(path)
        assert first.isbn.digits == second.isbn.digits

    @given(prefix=digits12)
    @settings(max_examples=100)
    async def test_valid_but_unstored_isbn_is_not_found(self, prefix: str) -> None:
        digits = prefix + check_digit(prefix)
        repo = DictRepository()
        with pytest.raises(BookNotFound):
            await GetBook(repo)(digits)

    @given(raw=st.text(alphabet=string.digits, min_size=0, max_size=20))
    @settings(max_examples=100)
    async def test_invalid_length_never_raises_isbn_errors(self, raw: str) -> None:
        """A malformed path value surfaces as 404, never as InvalidIsbn."""
        repo = DictRepository()
        await repo.save(_book("9783161484100"))
        try:
            Isbn13(raw)
        except InvalidIsbn:
            with pytest.raises(BookNotFound):
                await GetBook(repo)(raw)

    @given(prefix=digits12)
    @settings(max_examples=100)
    async def test_lookup_does_not_mutate_the_catalog(self, prefix: str) -> None:
        digits = prefix + check_digit(prefix)
        repo = DictRepository()
        await repo.save(_book(digits))
        before = await repo.count()
        await GetBook(repo)(digits)
        assert await repo.count() == before
