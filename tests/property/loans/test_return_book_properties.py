"""Property tests for the ReturnBook use case and RETURNED transition (LOAN-4)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from loans.application.get_loan import LoanNotFound
from loans.application.return_book import LoanNotReturnable, ReturnBook
from loans.domain.loan import Loan, LoanStatus
from loans.infrastructure.events import InMemoryEventPublisher
from tests.unit.loans.infrastructure.fakes import InMemoryLoanRepository

loan_ids = st.text(alphabet="abcdef0123456789", min_size=1, max_size=32)
user_ids = st.text(alphabet="abcdef0123456789", min_size=1, max_size=32)
isbns = st.text(alphabet="0123456789-", min_size=1, max_size=32).filter(lambda s: s.strip())
due_offsets = st.integers(min_value=-365, max_value=365)  # past and future due dates
non_active_statuses = st.sampled_from(
    [LoanStatus.PENDING, LoanStatus.REJECTED, LoanStatus.RETURNED]
)


def run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


def make_active_loan(loan_id: str, user_id: str, isbn: str, offset_days: int) -> Loan:
    loan = Loan(loan_id=loan_id, user_id=user_id, isbn=isbn)
    loan.activate(datetime(2026, 9, 2, tzinfo=timezone.utc) + timedelta(days=offset_days))
    return loan


class TestReturnTransitionProperties:
    @given(loan_id=loan_ids, user_id=user_ids, isbn=isbns, offset=due_offsets)
    @settings(max_examples=50)
    def test_return_always_keeps_identity_and_due_date(
        self, loan_id: str, user_id: str, isbn: str, offset: int
    ) -> None:
        loans = InMemoryLoanRepository()
        events = InMemoryEventPublisher()
        run(loans.save(make_active_loan(loan_id, user_id, isbn, offset)))

        loan = run(ReturnBook(loans, events)(loan_id))

        assert loan.status is LoanStatus.RETURNED
        assert (loan.loan_id, loan.user_id, loan.isbn) == (loan_id, user_id, isbn)
        stored = run(loans.find_by_id(loan_id))
        assert stored is not None
        assert stored.due_date == make_active_loan(loan_id, user_id, isbn, offset).due_date
        assert stored.status is LoanStatus.RETURNED

    @given(loan_id=loan_ids, user_id=user_ids, isbn=isbns, offset=due_offsets)
    @settings(max_examples=50)
    def test_return_always_publishes_one_book_returned_event_with_the_loan_isbn(
        self, loan_id: str, user_id: str, isbn: str, offset: int
    ) -> None:
        loans = InMemoryLoanRepository()
        events = InMemoryEventPublisher()
        run(loans.save(make_active_loan(loan_id, user_id, isbn, offset)))

        run(ReturnBook(loans, events)(loan_id))

        assert events.book_returned_events(loan_id) == [
            {"type": "book_returned", "loan_id": loan_id, "isbn": isbn}
        ]

    @given(loan_id=loan_ids, user_id=user_ids, isbn=isbns, offset=due_offsets)
    @settings(max_examples=50)
    def test_returning_a_returned_loan_is_rejected_with_a_single_event(
        self, loan_id: str, user_id: str, isbn: str, offset: int
    ) -> None:
        loans = InMemoryLoanRepository()
        events = InMemoryEventPublisher()
        run(loans.save(make_active_loan(loan_id, user_id, isbn, offset)))
        use_case = ReturnBook(loans, events)

        run(use_case(loan_id))
        with pytest.raises(LoanNotReturnable):
            run(use_case(loan_id))

        stored = run(loans.find_by_id(loan_id))
        assert stored is not None and stored.status is LoanStatus.RETURNED
        assert len(events.book_returned_events(loan_id)) == 1


class TestReturnRejectionProperties:
    @given(loan_id=loan_ids, status=non_active_statuses)
    @settings(max_examples=50)
    def test_a_non_active_loan_is_never_returned_and_publishes_no_event(
        self, loan_id: str, status: LoanStatus
    ) -> None:
        loans = InMemoryLoanRepository()
        events = InMemoryEventPublisher()
        loan = Loan(loan_id=loan_id, user_id="u", isbn="i", status=status)
        run(loans.save(loan))

        with pytest.raises(LoanNotReturnable):
            run(ReturnBook(loans, events)(loan_id))

        stored = run(loans.find_by_id(loan_id))
        assert stored is not None and stored.status is status
        assert events.events == []

    @given(loan_id=loan_ids)
    @settings(max_examples=50)
    def test_an_unknown_loan_is_never_returned_and_publishes_no_event(self, loan_id: str) -> None:
        loans = InMemoryLoanRepository()
        events = InMemoryEventPublisher()

        with pytest.raises(LoanNotFound):
            run(ReturnBook(loans, events)(loan_id))

        assert events.events == []
