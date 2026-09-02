"""Property tests for the ListUserLoans use case (LOAN-3 invariants)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from loans.application.list_user_loans import InvalidLoanQuery, ListUserLoans
from loans.domain.loan import Loan
from tests.unit.loans.infrastructure.fakes import (
    InMemoryLoanRepository as FakeLoanRepository,
)

BASE = datetime(2026, 1, 1, tzinfo=timezone.utc)
counts = st.integers(min_value=1, max_value=25)
page_sizes = st.integers(min_value=1, max_value=100)
foreign_loans = st.integers(min_value=1, max_value=10)


async def _seed_user(repo: FakeLoanRepository, user_id: str, count: int, offset: int = 0) -> None:
    """Seed ``count`` loans of ``user_id`` with distinct creation times."""
    for index in range(count):
        await repo.save(
            Loan(
                loan_id=f"{user_id}/loan-{index:02d}",
                user_id=user_id,
                isbn="978-3",
                created_at=BASE + timedelta(seconds=index + offset),
            )
        )


class TestListUserLoansProperties:
    @given(count=counts, page_size=page_sizes)
    @settings(max_examples=25)
    async def test_pages_tile_newest_first_ordering(self, count: int, page_size: int) -> None:
        """Walking every page lists each loan exactly once, newest first."""
        repo = FakeLoanRepository()
        await _seed_user(repo, "user-1", count)

        listed: list[Loan] = []
        for page in range(1, count // page_size + 2):
            result = await ListUserLoans(repo)("user-1", page=page, page_size=page_size)
            assert result.total == count
            assert result.page == page
            listed.extend(result.entries)

        expected = [f"user-1/loan-{index:02d}" for index in reversed(range(count))]
        assert [loan.loan_id for loan in listed] == expected

    @given(count=counts, foreign=foreign_loans)
    @settings(max_examples=25)
    async def test_other_users_loans_never_leak_into_the_listing(
        self, count: int, foreign: int
    ) -> None:
        """The listing contains only the requested user's loans, total and all."""
        repo = FakeLoanRepository()
        await _seed_user(repo, "user-1", count)
        await _seed_user(repo, "user-2", foreign)

        result = await ListUserLoans(repo)("user-1", page=1, page_size=100)

        assert result.total == count
        assert all(loan.user_id == "user-1" for loan in result.entries)

    @given(page=st.integers(min_value=-10, max_value=0))
    @settings(max_examples=10)
    async def test_pages_below_one_are_rejected(self, page: int) -> None:
        repo = FakeLoanRepository()
        with pytest.raises(InvalidLoanQuery):
            await ListUserLoans(repo)("user-1", page=page)

    @given(page_size=st.one_of(st.integers(max_value=0), st.integers(min_value=101)))
    @settings(max_examples=10)
    async def test_out_of_range_page_sizes_are_rejected(self, page_size: int) -> None:
        repo = FakeLoanRepository()
        with pytest.raises(InvalidLoanQuery):
            await ListUserLoans(repo)("user-1", page_size=page_size)

    @given(user_id=st.sampled_from(["", "   ", "\t", None]))
    @settings(max_examples=10)
    async def test_missing_or_blank_user_ids_are_rejected(self, user_id: str | None) -> None:
        repo = FakeLoanRepository()
        with pytest.raises(InvalidLoanQuery):
            await ListUserLoans(repo)(user_id)
