"""Property tests for the BookReturned use case (CAT-4 invariants)."""

from __future__ import annotations

import string

from hypothesis import given, settings
from hypothesis import strategies as st

from catalog.application.book_returned import BookReturned, ReturnStatus
from catalog.domain.book import Book
from catalog.domain.isbn import Isbn13
from tests.unit.catalog.infrastructure.fakes import InMemoryBookRepository as DictRepository
from tests.unit.catalog.infrastructure.fakes import (
    InMemoryProcessedLoanIdRepository as LoanIdRepository,
)


def check_digit(first_12: str) -> str:
    """Compute the ISBN-13 check digit for a 12-digit prefix."""
    total = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(first_12))
    return str((10 - total % 10) % 10)


digits12 = st.text(alphabet=string.digits, min_size=12, max_size=12)
loan_ids = st.text(alphabet=string.ascii_lowercase, min_size=1, max_size=8)
stocks = st.integers(min_value=0, max_value=10**6)
event_lists = st.lists(loan_ids, min_size=0, max_size=15)


def _book(isbn: str, stock: int) -> Book:
    """A well-formed book for seeding."""
    return Book(isbn=Isbn13(isbn), title="T", author="A", genre="G", stock=stock)


def _setup(isbn_digits: str, stock: int) -> tuple[DictRepository, BookReturned]:
    repo = DictRepository()
    handler = BookReturned(repo, LoanIdRepository())
    return repo, handler


class TestBookReturnedProperties:
    @given(prefix=digits12, stock=stocks, loan=loan_ids, repeats=st.integers(1, 10))
    @settings(max_examples=100)
    async def test_redelivering_the_same_event_is_idempotent(
        self, prefix: str, stock: int, loan: str, repeats: int
    ) -> None:
        digits = prefix + check_digit(prefix)
        repo, handler = _setup(digits, stock)
        await repo.save(_book(digits, stock))
        first = await handler(digits, loan)
        assert first is ReturnStatus.APPLIED
        for _ in range(repeats - 1):
            assert await handler(digits, loan) is ReturnStatus.IGNORED_ALREADY_PROCESSED
        found = await repo.find_by_isbn(Isbn13(digits))
        assert found is not None and found.stock == stock + 1

    @given(prefix=digits12, stock=stocks, loans=event_lists)
    @settings(max_examples=100)
    async def test_stock_grows_by_one_per_distinct_applied_loan(
        self, prefix: str, stock: int, loans: list[str]
    ) -> None:
        digits = prefix + check_digit(prefix)
        repo, handler = _setup(digits, stock)
        await repo.save(_book(digits, stock))
        for loan in loans:
            await handler(digits, loan)
        found = await repo.find_by_isbn(Isbn13(digits))
        assert found is not None and found.stock == stock + len(set(loans))

    @given(prefix=digits12, stock=stocks, loans=event_lists)
    @settings(max_examples=100)
    async def test_stock_never_drops_below_its_initial_value(
        self, prefix: str, stock: int, loans: list[str]
    ) -> None:
        digits = prefix + check_digit(prefix)
        repo, handler = _setup(digits, stock)
        await repo.save(_book(digits, stock))
        for loan in loans:
            await handler(digits, loan)
            found = await repo.find_by_isbn(Isbn13(digits))
            assert found is not None and found.stock >= stock

    @given(raw=st.text(alphabet=string.ascii_letters + string.digits, min_size=1, max_size=30))
    @settings(max_examples=100)
    async def test_events_that_do_not_match_the_catalog_change_nothing(self, raw: str) -> None:
        """Against an empty catalog every event must be ignored, whatever it is."""
        repo, handler = _setup("9783161484100", 4)
        result = await handler(raw, "loan-x")
        assert result in (
            ReturnStatus.IGNORED_INVALID_ISBN,
            ReturnStatus.IGNORED_UNKNOWN_BOOK,
        )
        assert await repo.count() == 0
