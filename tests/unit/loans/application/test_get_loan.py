"""Unit tests for the GetLoan use case (LOAN-2: view single loan by id)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from loans.application.get_loan import GetLoan, LoanNotFound
from loans.domain.loan import Loan, LoanStatus
from tests.unit.loans.infrastructure.fakes import (
    InMemoryLoanRepository as FakeLoanRepository,
)


def make_loan(loan_id: str = "loan-0001", status: LoanStatus = LoanStatus.PENDING) -> Loan:
    loan = Loan(loan_id=loan_id, user_id="user-1001", isbn="978-3-16-148410-0", status=status)
    if status is LoanStatus.ACTIVE:
        loan.due_date = datetime.now(timezone.utc) + timedelta(days=28)
    return loan


@pytest.mark.asyncio
async def test_returns_the_loan_for_a_known_id() -> None:
    loans = FakeLoanRepository()
    loan = make_loan()
    await loans.save(loan)

    result = await GetLoan(loans)("loan-0001")

    assert result is loan


@pytest.mark.asyncio
async def test_returns_the_loan_current_state_after_transitions() -> None:
    loans = FakeLoanRepository()
    loan = make_loan()
    await loans.save(loan)
    loan.activate(datetime.now(timezone.utc) + timedelta(days=28))
    await loans.save(loan)

    result = await GetLoan(loans)("loan-0001")

    assert result.status is LoanStatus.ACTIVE
    assert result.due_date is not None


@pytest.mark.asyncio
async def test_unknown_loan_id_raises_loan_not_found() -> None:
    loans = FakeLoanRepository()

    with pytest.raises(LoanNotFound):
        await GetLoan(loans)("loan-does-not-exist")
