"""Property tests for the ViewOverdueLoans use case (LOAN-5 invariants)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from loans.application.loan_paging import InvalidLoanQuery
from loans.application.view_overdue_loans import ViewOverdueLoans
from loans.domain.loan import Loan, LoanStatus
from tests.unit.loans.infrastructure.fakes import (
    InMemoryLoanRepository as FakeLoanRepository,
)

BASE = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
counts = st.integers(min_value=1, max_value=25)
page_sizes = st.integers(min_value=1, max_value=100)
due_offsets = st.integers(min_value=-30, max_value=30)
statuses = st.sampled_from([LoanStatus.ACTIVE, LoanStatus.PENDING, LoanStatus.REJECTED])


async def _seed(repo: FakeLoanRepository, n: int, status: LoanStatus, offset: int) -> None:
    """Seed ``n`` loans with distinct due dates and creation-independent ids."""
    for index in range(n):
        loan = Loan(
            loan_id=f"loan-{index:02d}",
            user_id=f"user-{index % 3}",
            isbn="978-3",
            status=status,
        )
        if status == LoanStatus.ACTIVE:
            loan.due_date = BASE + timedelta(hours=offset + index)
        await repo.save(loan)


class TestViewOverdueLoansProperties:
    @given(count=counts, page_size=page_sizes, offset=due_offsets)
    @settings(max_examples=25)
    async def test_pages_tile_due_date_ascending_ordering(
        self, count: int, page_size: int, offset: int
    ) -> None:
        """Walking every page lists each overdue loan exactly once, oldest due first."""
        repo = FakeLoanRepository()
        await _seed(repo, count, LoanStatus.ACTIVE, offset)
        overdue = [f"loan-{index:02d}" for index in range(count) if offset + index < 0]
        expected = sorted(overdue)

        listed: list[Loan] = []
        for page in range(1, count // page_size + 2):
            result = await ViewOverdueLoans(repo, clock=lambda: BASE)(
                page=page, page_size=page_size
            )
            assert result.total == len(overdue)
            assert result.page == page
            listed.extend(result.entries)

        assert [loan.loan_id for loan in listed] == expected
        assert all(loan.due_date < BASE for loan in listed)

    @given(count=counts)
    @settings(max_examples=25)
    async def test_only_active_past_due_loans_are_listed(self, count: int) -> None:
        """Non-ACTIVE and not-yet-due loans never appear, whatever their due date."""
        repo = FakeLoanRepository()
        await _seed(repo, count, LoanStatus.ACTIVE, 5)
        await _seed(repo, count, LoanStatus.PENDING, -5)
        await _seed(repo, count, LoanStatus.REJECTED, -5)

        result = await ViewOverdueLoans(repo, clock=lambda: BASE)(page=1, page_size=100)

        assert result.total == 0
        assert result.entries == ()

    @given(page=st.integers(min_value=-10, max_value=0))
    @settings(max_examples=10)
    async def test_pages_below_one_are_rejected(self, page: int) -> None:
        with pytest.raises(InvalidLoanQuery):
            await ViewOverdueLoans(FakeLoanRepository(), clock=lambda: BASE)(page=page)

    @given(page_size=st.one_of(st.integers(max_value=0), st.integers(min_value=101)))
    @settings(max_examples=10)
    async def test_out_of_range_page_sizes_are_rejected(self, page_size: int) -> None:
        with pytest.raises(InvalidLoanQuery):
            await ViewOverdueLoans(FakeLoanRepository(), clock=lambda: BASE)(page_size=page_size)
