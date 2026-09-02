"""Unit tests for the ReturnBook use case (LOAN-4 application layer)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from loans.application.get_loan import LoanNotFound
from loans.application.return_book import LoanNotReturnable, ReturnBook
from loans.domain.loan import Loan, LoanStatus
from loans.infrastructure.events import InMemoryEventPublisher
from tests.unit.loans.infrastructure.fakes import InMemoryLoanRepository

DUE_DATE = datetime(2026, 10, 1, tzinfo=timezone.utc)


def make_use_case(loans: InMemoryLoanRepository, events: InMemoryEventPublisher) -> ReturnBook:
    return ReturnBook(loans, events)


async def seed_loan(
    loans: InMemoryLoanRepository, status: LoanStatus, due: datetime | None = None
) -> Loan:
    loan = Loan(loan_id="loan-2001", user_id="user-1001", isbn="978-3-16-148410-0", status=status)
    if due is not None:
        loan.due_date = due
    await loans.save(loan)
    return loan


class TestReturnBookSuccess:
    @pytest.mark.asyncio
    async def test_active_loan_is_transitioned_to_returned(self) -> None:
        loans = InMemoryLoanRepository()
        await seed_loan(loans, LoanStatus.ACTIVE, due=DUE_DATE)
        events = InMemoryEventPublisher()

        loan = await make_use_case(loans, events)("loan-2001")

        assert loan.status is LoanStatus.RETURNED
        stored = await loans.find_by_id("loan-2001")
        assert stored is not None and stored.status is LoanStatus.RETURNED

    @pytest.mark.asyncio
    async def test_return_keeps_the_due_date_the_loan_carried_as_active(self) -> None:
        loans = InMemoryLoanRepository()
        await seed_loan(loans, LoanStatus.ACTIVE, due=DUE_DATE)
        events = InMemoryEventPublisher()

        loan = await make_use_case(loans, events)("loan-2001")

        assert loan.due_date == DUE_DATE
        stored = await loans.find_by_id("loan-2001")
        assert stored is not None and stored.due_date == DUE_DATE

    @pytest.mark.asyncio
    async def test_publishes_book_returned_event_with_loan_id_and_isbn(self) -> None:
        loans = InMemoryLoanRepository()
        await seed_loan(loans, LoanStatus.ACTIVE, due=DUE_DATE)
        events = InMemoryEventPublisher()

        await make_use_case(loans, events)("loan-2001")

        assert events.book_returned_events("loan-2001") == [
            {"type": "book_returned", "loan_id": "loan-2001", "isbn": "978-3-16-148410-0"}
        ]

    @pytest.mark.asyncio
    async def test_publishes_after_persist(self) -> None:
        loans = InMemoryLoanRepository()
        await seed_loan(loans, LoanStatus.ACTIVE, due=DUE_DATE)
        events = InMemoryEventPublisher()
        use_case = make_use_case(loans, events)

        loan = await use_case("loan-2001")

        stored = await loans.find_by_id("loan-2001")
        assert stored is not None and stored.status is LoanStatus.RETURNED
        assert loan.loan_id == "loan-2001"


class TestReturnBookRejection:
    @pytest.mark.asyncio
    async def test_unknown_loan_raises_and_publishes_nothing(self) -> None:
        loans = InMemoryLoanRepository()
        events = InMemoryEventPublisher()

        with pytest.raises(LoanNotFound):
            await make_use_case(loans, events)("loan-does-not-exist")

        assert events.events == []

    @pytest.mark.parametrize(
        "status", [LoanStatus.PENDING, LoanStatus.REJECTED, LoanStatus.RETURNED]
    )
    @pytest.mark.asyncio
    async def test_non_active_loan_rejected_status_unchanged_and_no_event(
        self, status: LoanStatus
    ) -> None:
        loans = InMemoryLoanRepository()
        await seed_loan(loans, status)
        events = InMemoryEventPublisher()

        with pytest.raises(LoanNotReturnable):
            await make_use_case(loans, events)("loan-2001")

        stored = await loans.find_by_id("loan-2001")
        assert stored is not None and stored.status is status
        assert events.events == []

    @pytest.mark.asyncio
    async def test_rejecting_an_already_returned_loan_changes_nothing(self) -> None:
        loans = InMemoryLoanRepository()
        await seed_loan(loans, LoanStatus.ACTIVE, due=DUE_DATE)
        events = InMemoryEventPublisher()
        use_case = make_use_case(loans, events)

        first = await use_case("loan-2001")
        with pytest.raises(LoanNotReturnable):
            await use_case("loan-2001")

        assert first.status is LoanStatus.RETURNED
        stored = await loans.find_by_id("loan-2001")
        assert stored is not None and stored.status is LoanStatus.RETURNED
        assert len(events.book_returned_events("loan-2001")) == 1
