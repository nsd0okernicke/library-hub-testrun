"""Property tests for the loans domain (LOAN-1 invariants)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from loans.application.borrow_book import BorrowBook
from loans.application.reservation_result import ReservationResult
from loans.domain.loan import InvalidLoan, Loan, LoanStatus
from loans.domain.user import User
from loans.infrastructure.events import InMemoryEventPublisher
from tests.unit.loans.infrastructure.fakes import (
    InMemoryLoanRepository,
    InMemoryUserRepository,
)

loan_ids = st.text(alphabet="abcdef0123456789", min_size=1, max_size=32)
user_ids = st.text(alphabet="abcdef0123456789", min_size=1, max_size=32)
isbns = st.text(alphabet="0123456789-", min_size=1, max_size=32).filter(lambda s: s.strip())
terms = st.integers(min_value=1, max_value=365)


def run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


class TestLoanEntityProperties:
    @given(loan_id=loan_ids, user_id=user_ids, isbn=isbns)
    @settings(max_examples=100)
    def test_a_fresh_loan_is_always_pending_without_due_date(
        self, loan_id: str, user_id: str, isbn: str
    ) -> None:
        loan = Loan(loan_id=loan_id, user_id=user_id, isbn=isbn)
        assert loan.status == LoanStatus.PENDING
        assert loan.due_date is None

    @given(loan_id=loan_ids, user_id=user_ids, isbn=isbns)
    @settings(max_examples=100)
    def test_blank_identity_fields_are_always_rejected(
        self, loan_id: str, user_id: str, isbn: str
    ) -> None:
        kwargs = {"loan_id": loan_id, "user_id": user_id, "isbn": isbn}
        for field in ("loan_id", "user_id", "isbn"):
            kwargs[field] = " " * 3
            with pytest.raises(InvalidLoan):
                Loan(**kwargs)
            kwargs[field] = (
                loan_id if field == "loan_id" else (user_id if field == "user_id" else isbn)
            )

    @given(term=terms)
    @settings(max_examples=50)
    def test_rejected_loans_never_carry_a_due_date(self, term: int) -> None:
        loan = Loan(loan_id="l", user_id="u", isbn="i")
        loan.activate(datetime(2026, 9, 2, tzinfo=timezone.utc) + timedelta(days=term))
        loan.reject()
        assert loan.status == LoanStatus.REJECTED
        assert loan.due_date is None


class TestBorrowAndResultInvariants:
    @given(user_id=user_ids, isbn=isbns)
    @settings(max_examples=50)
    def test_borrow_always_yields_a_pending_loan_and_an_event(
        self, user_id: str, isbn: str
    ) -> None:
        users = InMemoryUserRepository()
        loans = InMemoryLoanRepository()
        events = InMemoryEventPublisher()
        run(users.save(User(user_id=user_id, name=user_id, email=f"{user_id}@x.com")))

        loan = run(BorrowBook(users, loans, events)(user_id, isbn))

        assert loan.status == LoanStatus.PENDING
        stored = run(loans.find_by_id(loan.loan_id))
        assert stored is not None
        assert events.loan_request_events(loan.loan_id)[0]["user_id"] == user_id
        assert events.loan_request_events(loan.loan_id)[0]["isbn"] == isbn

    @given(user_id=user_ids, isbn=isbns, term=terms)
    @settings(max_examples=50)
    def test_active_result_always_sets_due_date_to_now_plus_term(
        self, user_id: str, isbn: str, term: int
    ) -> None:
        now = datetime(2026, 9, 2, 12, 0, tzinfo=timezone.utc)
        users = InMemoryUserRepository()
        loans = InMemoryLoanRepository()
        events = InMemoryEventPublisher()
        run(users.save(User(user_id=user_id, name=user_id, email=f"{user_id}@x.com")))
        loan = run(BorrowBook(users, loans, events)(user_id, isbn))

        result = run(
            ReservationResult(loans, due_date_term=timedelta(days=term), clock=lambda: now)(
                loan.loan_id, "ACTIVE"
            )
        )

        assert result is not None
        assert result.status == LoanStatus.ACTIVE
        assert result.due_date == now + timedelta(days=term)

    @given(user_id=user_ids, isbn=isbns)
    @settings(max_examples=50)
    def test_rejected_loan_stays_queryable(self, user_id: str, isbn: str) -> None:
        users = InMemoryUserRepository()
        loans = InMemoryLoanRepository()
        events = InMemoryEventPublisher()
        run(users.save(User(user_id=user_id, name=user_id, email=f"{user_id}@x.com")))
        loan = run(BorrowBook(users, loans, events)(user_id, isbn))

        result = run(ReservationResult(loans)(loan.loan_id, "REJECTED"))

        assert result is not None
        assert result.status == LoanStatus.REJECTED
        stored = run(loans.find_by_id(loan.loan_id))
        assert stored is not None, "a rejected loan must remain queryable"

    @given(loan_id=loan_ids, result=st.sampled_from(["ACTIVE", "REJECTED"]))
    @settings(max_examples=50)
    def test_a_result_for_an_unknown_loan_is_always_ignored(
        self, loan_id: str, result: str
    ) -> None:
        assert run(ReservationResult(InMemoryLoanRepository())(loan_id, result)) is None
