"""Unit tests for the ReservationResult use case (LOAN-1 application layer)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from loans.application.reservation_result import (
    DEFAULT_DUE_DATE_TERM,
    InvalidReservationResult,
    ReservationResult,
)
from loans.domain.loan import Loan, LoanStatus
from tests.unit.loans.infrastructure.fakes import InMemoryLoanRepository

NOW = datetime(2026, 9, 2, 12, 0, tzinfo=timezone.utc)


def make_loan() -> Loan:
    loan = Loan(loan_id="loan-1", user_id="user-1", isbn="978-3")
    return loan


class TestReservationResultActive:
    @pytest.mark.asyncio
    async def test_active_sets_due_date_to_default_28_days(self) -> None:
        loans = InMemoryLoanRepository()
        await loans.save(make_loan())
        handler = ReservationResult(loans, clock=lambda: NOW)

        loan = await handler("loan-1", "ACTIVE")

        assert loan is not None
        assert loan.status == LoanStatus.ACTIVE
        assert loan.due_date == NOW + timedelta(days=28)
        stored = await loans.find_by_id("loan-1")
        assert stored is not None and stored.status == LoanStatus.ACTIVE

    @pytest.mark.asyncio
    async def test_active_uses_configured_term(self) -> None:
        loans = InMemoryLoanRepository()
        await loans.save(make_loan())
        handler = ReservationResult(loans, due_date_term=timedelta(days=30), clock=lambda: NOW)

        loan = await handler("loan-1", "ACTIVE")

        assert loan is not None and loan.due_date == NOW + timedelta(days=30)

    def test_default_term_is_28_days(self) -> None:
        assert timedelta(days=28) == DEFAULT_DUE_DATE_TERM


class TestReservationResultRejected:
    @pytest.mark.asyncio
    async def test_rejected_keeps_loan_without_due_date(self) -> None:
        loans = InMemoryLoanRepository()
        await loans.save(make_loan())
        handler = ReservationResult(loans)

        loan = await handler("loan-1", "REJECTED")

        assert loan is not None
        assert loan.status == LoanStatus.REJECTED
        assert loan.due_date is None
        stored = await loans.find_by_id("loan-1")
        assert stored is not None, "the loan must stay queryable"


class TestReservationResultEdgeCases:
    @pytest.mark.asyncio
    async def test_unknown_loan_id_is_ignored(self) -> None:
        handler = ReservationResult(InMemoryLoanRepository())
        assert await handler("loan-does-not-exist", "ACTIVE") is None

    @pytest.mark.asyncio
    async def test_unknown_result_value_raises(self) -> None:
        loans = InMemoryLoanRepository()
        await loans.save(make_loan())
        handler = ReservationResult(loans, clock=lambda: NOW)

        with pytest.raises(InvalidReservationResult):
            await handler("loan-1", "MAYBE")
