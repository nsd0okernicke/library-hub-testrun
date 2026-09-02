"""Property tests for the GetLoan use case (LOAN-2 invariants)."""

from __future__ import annotations

import string
from datetime import datetime, timedelta, timezone

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from loans.application.get_loan import GetLoan, LoanNotFound
from loans.domain.loan import Loan, LoanStatus
from tests.unit.loans.infrastructure.fakes import (
    InMemoryLoanRepository as FakeLoanRepository,
)

loan_ids = st.text(alphabet=string.ascii_lowercase + string.digits, min_size=1, max_size=16)
foreign_ids = st.text(alphabet=string.ascii_lowercase, min_size=1, max_size=16).filter(
    lambda s: s != "loan-1"
)


def _loan(loan_id: str) -> Loan:
    return Loan(loan_id=loan_id, user_id="u-1", isbn="978-3-16-148410-0")


class TestGetLoanProperties:
    @given(loan_id=loan_ids)
    @settings(max_examples=50)
    async def test_round_trip_returns_the_same_loan(self, loan_id: str) -> None:
        """A loan that was saved is returned unchanged for its own id."""
        loans = FakeLoanRepository()
        loan = _loan(loan_id)
        await loans.save(loan)

        result = await GetLoan(loans)(loan_id)

        assert result is loan

    @given(missing_id=foreign_ids)
    @settings(max_examples=50)
    async def test_unknown_ids_raise_loan_not_found(self, missing_id: str) -> None:
        """Any id that was never saved raises LoanNotFound and changes nothing."""
        loans = FakeLoanRepository()
        await loans.save(_loan("loan-1"))

        with pytest.raises(LoanNotFound):
            await GetLoan(loans)(missing_id)

        assert await loans.count() == 1

    @given(days=st.integers(min_value=1, max_value=365))
    @settings(max_examples=25)
    async def test_view_reflects_the_current_state_after_activation(self, days: int) -> None:
        """A state change applied after the borrow is visible to the next view."""
        loans = FakeLoanRepository()
        loan = _loan("loan-1")
        await loans.save(loan)
        assert (await GetLoan(loans)("loan-1")).status is LoanStatus.PENDING

        loan.activate(datetime.now(timezone.utc) + timedelta(days=days))
        await loans.save(loan)

        current = await GetLoan(loans)("loan-1")

        assert current.status is LoanStatus.ACTIVE
        assert current.due_date is not None
