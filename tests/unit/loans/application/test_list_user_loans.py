"""Unit tests for the ListUserLoans use case (LOAN-3)."""

from __future__ import annotations

import dataclasses
from datetime import datetime, timedelta, timezone

import pytest

from loans.application.list_user_loans import InvalidLoanQuery, ListUserLoans
from loans.domain.loan import Loan
from tests.unit.loans.infrastructure.fakes import (
    InMemoryLoanRepository as FakeLoanRepository,
)

TS = datetime(2026, 1, 1, 9, 0, tzinfo=timezone.utc)


def _loan(loan_id: str, user_id: str, created_at: datetime) -> Loan:
    return Loan(loan_id=loan_id, user_id=user_id, isbn="978-3", created_at=created_at)


@pytest.fixture()
async def loans() -> FakeLoanRepository:
    repo = FakeLoanRepository()
    await repo.save(_loan("loan-1", "user-1", TS))
    await repo.save(_loan("loan-2", "user-1", TS + timedelta(days=2)))
    await repo.save(_loan("loan-3", "user-1", TS + timedelta(days=1)))
    await repo.save(_loan("loan-9", "user-2", TS + timedelta(days=3)))
    return repo


class TestListUserLoans:
    @pytest.mark.asyncio
    async def test_returns_only_the_requested_users_loans_newest_first(self, loans) -> None:
        page = await ListUserLoans(loans)("user-1")
        assert [loan.loan_id for loan in page.entries] == ["loan-2", "loan-3", "loan-1"]
        assert page.total == 3
        assert page.page == 1
        assert page.page_size == 20

    @pytest.mark.asyncio
    async def test_ties_on_created_at_break_by_loan_id_ascending(self, loans) -> None:
        await loans.save(_loan("loan-b", "user-1", TS + timedelta(days=5)))
        await loans.save(_loan("loan-a", "user-1", TS + timedelta(days=5)))
        page = await ListUserLoans(loans)("user-1")
        ids = [loan.loan_id for loan in page.entries]
        assert ids.index("loan-a") < ids.index("loan-b")

    @pytest.mark.asyncio
    async def test_unknown_user_yields_empty_page_not_error(self, loans) -> None:
        page = await ListUserLoans(loans)("user-9999")
        assert page.entries == ()
        assert page.total == 0

    @pytest.mark.asyncio
    async def test_page_and_page_size_are_applied(self, loans) -> None:
        page = await ListUserLoans(loans)("user-1", page=2, page_size=2)
        assert [loan.loan_id for loan in page.entries] == ["loan-1"]
        assert page.total == 3
        assert page.page == 2
        assert page.page_size == 2

    @pytest.mark.asyncio
    async def test_page_beyond_last_page_is_empty_but_total_full(self, loans) -> None:
        page = await ListUserLoans(loans)("user-1", page=3, page_size=2)
        assert page.entries == ()
        assert page.total == 3

    @pytest.mark.asyncio
    @pytest.mark.parametrize("user_id", ["", "   ", None])
    async def test_missing_or_blank_user_id_is_rejected(self, loans, user_id: str | None) -> None:
        with pytest.raises(InvalidLoanQuery):
            await ListUserLoans(loans)(user_id)

    @pytest.mark.asyncio
    @pytest.mark.parametrize(("page", "page_size"), [(0, 10), (1, 0), (1, 101), (-1, 5), (1, 1000)])
    async def test_out_of_range_pagination_is_rejected(
        self, loans, page: int, page_size: int
    ) -> None:
        with pytest.raises(InvalidLoanQuery):
            await ListUserLoans(loans)("user-1", page=page, page_size=page_size)

    @pytest.mark.asyncio
    async def test_max_page_size_is_accepted(self, loans) -> None:
        page = await ListUserLoans(loans)("user-1", page=1, page_size=100)
        assert page.page_size == 100

    @pytest.mark.asyncio
    async def test_min_page_and_page_size_are_accepted(self, loans) -> None:
        page = await ListUserLoans(loans)("user-1", page=1, page_size=1)
        assert page.page == 1
        assert page.page_size == 1

    @pytest.mark.asyncio
    @pytest.mark.parametrize("bad_page", ["2", True])
    async def test_non_integer_page_is_rejected(self, loans, bad_page: object) -> None:
        with pytest.raises(InvalidLoanQuery):
            await ListUserLoans(loans)("user-1", page=bad_page)

    @pytest.mark.asyncio
    @pytest.mark.parametrize("bad_page_size", ["5", True])
    async def test_non_integer_page_size_is_rejected(self, loans, bad_page_size: object) -> None:
        with pytest.raises(InvalidLoanQuery):
            await ListUserLoans(loans)("user-1", page_size=bad_page_size)

    @pytest.mark.asyncio
    async def test_loan_page_is_immutable(self, loans) -> None:
        page = await ListUserLoans(loans)("user-1")
        with pytest.raises(dataclasses.FrozenInstanceError):
            page.total = 0
