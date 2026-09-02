"""Unit tests for the Loan domain entity (LOAN-1)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from loans.domain.loan import InvalidLoan, Loan, LoanStatus


class TestLoanConstruction:
    def test_fresh_loan_is_pending_without_due_date(self) -> None:
        loan = Loan(loan_id="loan-1", user_id="user-1", isbn="978-3-16-148410-0")
        assert loan.status == LoanStatus.PENDING
        assert loan.due_date is None

    @pytest.mark.parametrize("field", ["loan_id", "user_id", "isbn"])
    @pytest.mark.parametrize("blank", ["", "   "])
    def test_blank_identity_fields_are_rejected(self, field: str, blank: str) -> None:
        kwargs = {"loan_id": "loan-1", "user_id": "user-1", "isbn": "978-3"}
        kwargs[field] = blank
        with pytest.raises(InvalidLoan):
            Loan(**kwargs)

    def test_status_string_is_coerced_to_enum(self) -> None:
        loan = Loan(loan_id="l", user_id="u", isbn="i", status="REJECTED")
        # isinstance, not just equality: LoanStatus is a str-enum, so a raw
        # string would compare equal without having been coerced.
        assert isinstance(loan.status, LoanStatus)
        assert loan.status is LoanStatus.REJECTED


class TestLoanCreatedAt:
    def test_created_at_defaults_to_the_construction_moment(self) -> None:
        before = datetime.now(timezone.utc)
        loan = Loan(loan_id="l", user_id="u", isbn="i")
        after = datetime.now(timezone.utc)
        assert loan.created_at is not None
        assert before <= loan.created_at <= after

    def test_explicit_created_at_is_kept(self) -> None:
        ts = datetime(2026, 1, 1, 9, 0, tzinfo=timezone.utc)
        loan = Loan(loan_id="l", user_id="u", isbn="i", created_at=ts)
        assert loan.created_at == ts


class TestLoanTransitions:
    def test_activate_sets_status_and_due_date(self) -> None:
        loan = Loan(loan_id="l", user_id="u", isbn="i")
        due = datetime(2026, 9, 30, tzinfo=timezone.utc)
        loan.activate(due)
        assert loan.status == LoanStatus.ACTIVE
        assert loan.due_date == due

    def test_reject_clears_due_date(self) -> None:
        loan = Loan(loan_id="l", user_id="u", isbn="i")
        loan.activate(datetime(2026, 9, 30, tzinfo=timezone.utc))
        loan.reject()
        assert loan.status == LoanStatus.REJECTED
        assert loan.due_date is None


class TestLoanReturn:
    def test_returned_is_a_loan_status(self) -> None:
        assert LoanStatus.RETURNED.value == "RETURNED"

    def test_return_book_transitions_active_to_returned(self) -> None:
        loan = Loan(loan_id="l", user_id="u", isbn="i")
        due = datetime(2026, 9, 30, tzinfo=timezone.utc)
        loan.activate(due)
        loan.return_book()
        assert loan.status == LoanStatus.RETURNED

    def test_return_book_keeps_the_due_date(self) -> None:
        loan = Loan(loan_id="l", user_id="u", isbn="i")
        due = datetime(2026, 9, 30, tzinfo=timezone.utc)
        loan.activate(due)
        loan.return_book()
        assert loan.due_date == due

    def test_return_book_keeps_identity_fields(self) -> None:
        loan = Loan(loan_id="l", user_id="u", isbn="i")
        loan.activate(datetime(2026, 9, 30, tzinfo=timezone.utc))
        loan.return_book()
        assert (loan.loan_id, loan.user_id, loan.isbn) == ("l", "u", "i")
