"""Property tests for the AddStock use case (CAT-6).

Invariants verified here, kept separate from the normal unit coverage:
- a valid addition increases the stock by exactly the requested count,
  and the reported available count equals the persisted stock;
- a rejected request (invalid count or invalid ISBN) changes no stock;
- hyphenated and unhyphenated forms of the same ISBN always address the
  same book, and the result reports the normalized digit form.
"""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from catalog.application.add_stock import AddStock, InvalidStockInput
from catalog.application.get_book import BookNotFound
from catalog.domain.book import Book
from catalog.domain.isbn import Isbn13
from tests.unit.catalog.infrastructure.fakes import (
    InMemoryBookRepository as FakeRepository,
)


async def _seed(repo: FakeRepository, isbn: str, stock: int) -> None:
    await repo.save(
        Book(
            isbn=Isbn13(isbn),
            title="Dune",
            author="Frank Herbert",
            genre="Science Fiction",
            stock=stock,
        )
    )


@settings(max_examples=100)
@given(
    stock=st.integers(min_value=0, max_value=10_000),
    count=st.integers(min_value=1, max_value=10_000),
)
async def test_addition_increases_stock_by_exactly_count(stock: int, count: int) -> None:
    repo = FakeRepository()
    await _seed(repo, "978-3-16-148410-0", stock)
    result = await AddStock(repo)("9783161484100", count)
    assert result.available_count == stock + count
    book = await repo.find_by_isbn(Isbn13("9783161484100"))
    assert book is not None
    assert book.stock == stock + count


@settings(max_examples=100)
@given(count=st.one_of(st.integers(max_value=0), st.booleans()))
async def test_rejected_count_changes_no_stock(count: object) -> None:
    repo = FakeRepository()
    await _seed(repo, "978-3-16-148410-0", 3)
    with pytest.raises(InvalidStockInput):
        await AddStock(repo)("978-3-16-148410-0", count)
    book = await repo.find_by_isbn(Isbn13("9783161484100"))
    assert book is not None
    assert book.stock == 3


@settings(max_examples=100)
@given(
    stock=st.integers(min_value=0, max_value=1_000),
    count=st.integers(min_value=1, max_value=1_000),
    hyphenated=st.booleans(),
)
async def test_hyphenated_and_digit_forms_address_the_same_book(
    stock: int, count: int, hyphenated: bool
) -> None:
    repo = FakeRepository()
    await _seed(repo, "978-3-16-148410-0", stock)
    isbn = "978-3-16-148410-0" if hyphenated else "9783161484100"
    result = await AddStock(repo)(isbn, count)
    assert result.isbn.digits == "9783161484100"
    book = await repo.find_by_isbn(Isbn13("9783161484100"))
    assert book is not None
    assert book.stock == stock + count


@settings(max_examples=50)
@given(
    stock=st.integers(min_value=0, max_value=1_000),
    count=st.integers(min_value=1, max_value=1_000),
)
async def test_unknown_valid_isbn_rejected_and_no_book_created(stock: int, count: int) -> None:
    repo = FakeRepository()
    await _seed(repo, "978-3-16-148410-0", stock)
    with pytest.raises(BookNotFound):
        await AddStock(repo)("978-3-16-148412-4", count)
    assert await repo.find_by_isbn(Isbn13("978-3-16-148412-4")) is None
    book = await repo.find_by_isbn(Isbn13("9783161484100"))
    assert book is not None
    assert book.stock == stock
