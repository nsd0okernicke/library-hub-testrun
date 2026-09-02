"""Unit tests for the ViewOverdueLoans use case (LOAN-5)."""

from __future__ import annotations

import dataclasses
from datetime import datetime, timedelta, timezone

import pytest

from loans.application.loan_paging import InvalidLoanQuery
from loans.application.view_overdue_loans import ViewOverdueLoans
from loans.domain.loan import Loan, LoanStatus
from tests.unit.loans.infrastructure.fakes import (
    InMemoryLoanRepository as FakeLoanRepository,
)

NOW = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)


def _active(loan_id: str, due_date: datetime, user_id: str = "user-1") -> Loan:
    return Loan(
        loan_id=loan_id,
        user_id=user_id,
        isbn="978-3",
        status=LoanStatus.ACTIVE,
        due_date=due_date,
    )


@pytest.fixture()
async def loans() -> FakeLoanRepository:
    repo = FakeLoanRepository()
    await repo.save(_active("loan-1", NOW - timedelta(days=3)))
    await repo.save(_active("loan-2", NOW - timedelta(days=1), user_id="user-2"))
    await repo.save(_active("loan-3", NOW + timedelta(days=5)))
    await repo.save(
        Loan(loan_id="loan-4", user_id="user-1", isbn="978-3", status=LoanStatus.PENDING)
    )
    returned = Loan(
        loan_id="loan-5",
        user_id="user-1",
        isbn="978-3",
        status=LoanStatus.RETURNED,
        due_date=NOW - timedelta(days=2),
    )
    await repo.save(returned)
    return repo


def _use_case(repo: FakeLoanRepository) -> ViewOverdueLoans:
    return ViewOverdueLoans(repo, clock=lambda: NOW)


class TestViewOverdueLoans:
    @pytest.mark.asyncio
    async def test_lists_overdue_loans_across_all_users(self, loans) -> None:
        page = await _use_case(loans)()
        assert [loan.loan_id for loan in page.entries] == ["loan-1", "loan-2"]
        assert page.total == 2

    @pytest.mark.asyncio
    async def test_orders_by_due_date_ascending_most_overdue_first(self, loans) -> None:
        page = await _use_case(loans)()
        assert [loan.loan_id for loan in page.entries] == ["loan-1", "loan-2"]
        assert all(loan.status == LoanStatus.ACTIVE for loan in page.entries)

    @pytest.mark.asyncio
    async def test_ties_on_due_date_break_by_loan_id_ascending(self, loans) -> None:
        await loans.save(_active("loan-b", NOW - timedelta(days=4)))
        await loans.save(_active("loan-a", NOW - timedelta(days=4)))
        page = await _use_case(loans)()
        ids = [loan.loan_id for loan in page.entries]
        assert ids.index("loan-a") < ids.index("loan-b")
        assert ids.index("loan-b") < ids.index("loan-1")

    @pytest.mark.asyncio
    async def test_active_loan_due_exactly_now_is_not_overdue(self, loans) -> None:
        await loans.save(_active("loan-exact", NOW))
        page = await _use_case(loans)()
        assert all(loan.loan_id != "loan-exact" for loan in page.entries)
        assert page.total == 2

    @pytest.mark.asyncio
    async def test_future_due_dates_are_excluded(self, loans) -> None:
        page = await _use_case(loans)()
        assert all(loan.loan_id != "loan-3" for loan in page.entries)

    @pytest.mark.asyncio
    async def test_pending_and_returned_loans_are_excluded(self, loans) -> None:
        page = await _use_case(loans)()
        ids = [loan.loan_id for loan in page.entries]
        assert "loan-4" not in ids
        assert "loan-5" not in ids

    @pytest.mark.asyncio
    async def test_empty_repository_yields_empty_page(self) -> None:
        page = await _use_case(FakeLoanRepository())()
        assert page.entries == ()
        assert page.total == 0
        assert page.page == 1
        assert page.page_size == 20

    @pytest.mark.asyncio
    async def test_page_and_page_size_are_applied(self, loans) -> None:
        await loans.save(_active("loan-0", NOW - timedelta(days=7)))
        page = await _use_case(loans)(page=2, page_size=2)
        assert [loan.loan_id for loan in page.entries] == ["loan-2"]
        assert page.total == 3
        assert page.page == 2
        assert page.page_size == 2

    @pytest.mark.asyncio
    async def test_page_beyond_last_page_is_empty_but_total_full(self, loans) -> None:
        page = await _use_case(loans)(page=5, page_size=1)
        assert page.entries == ()
        assert page.total == 2

    @pytest.mark.asyncio
    @pytest.mark.parametrize(("page", "page_size"), [(0, 10), (1, 0), (1, 101), (-1, 5)])
    async def test_out_of_range_pagination_is_rejected(
        self, loans, page: int, page_size: int
    ) -> None:
        with pytest.raises(InvalidLoanQuery):
            await _use_case(loans)(page=page, page_size=page_size)

    @pytest.mark.asyncio
    @pytest.mark.parametrize("bad_page", ["2", True])
    async def test_non_integer_page_is_rejected(self, loans, bad_page: object) -> None:
        with pytest.raises(InvalidLoanQuery):
            await _use_case(loans)(page=bad_page)

    @pytest.mark.asyncio
    @pytest.mark.parametrize("bad_page_size", ["5", True])
    async def test_non_integer_page_size_is_rejected(self, loans, bad_page_size: object) -> None:
        with pytest.raises(InvalidLoanQuery):
            await _use_case(loans)(page_size=bad_page_size)

    @pytest.mark.asyncio
    async def test_max_page_size_is_accepted(self, loans) -> None:
        page = await _use_case(loans)(page=1, page_size=100)
        assert page.page_size == 100

    @pytest.mark.asyncio
    async def test_loan_page_is_immutable(self, loans) -> None:
        page = await _use_case(loans)()
        with pytest.raises(dataclasses.FrozenInstanceError):
            page.total = 0

    @pytest.mark.asyncio
    async def test_clock_is_called_per_request(self) -> None:
        calls: list[float] = []

        def clock() -> datetime:
            calls.append(1.0)
            return NOW

        page = await ViewOverdueLoans(FakeLoanRepository(), clock=clock)()
        assert calls == [1.0]
        assert page.total == 0
