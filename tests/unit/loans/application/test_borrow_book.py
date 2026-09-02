"""Unit tests for the BorrowBook use case (LOAN-1 application layer)."""

from __future__ import annotations

import pytest

from loans.application.borrow_book import BorrowBook, InvalidBorrowInput, UnknownUser
from loans.domain.loan import LoanStatus
from loans.domain.user import User
from loans.infrastructure.events import InMemoryEventPublisher
from tests.unit.loans.infrastructure.fakes import (
    InMemoryLoanRepository,
    InMemoryUserRepository,
)


def make_use_case(users, loans, events, loan_id_factory=None) -> BorrowBook:
    return BorrowBook(users, loans, events, loan_id_factory=loan_id_factory)


class TestBorrowBookSuccess:
    @pytest.mark.asyncio
    async def test_creates_pending_loan_with_generated_id(self) -> None:
        users = InMemoryUserRepository()
        await users.save(User(user_id="user-1", name="Alice", email="a@example.com"))
        loans = InMemoryLoanRepository()
        events = InMemoryEventPublisher()

        loan = await make_use_case(users, loans, events)("user-1", "978-3-16-148410-0")

        assert loan.status == LoanStatus.PENDING
        assert loan.due_date is None
        assert loan.loan_id
        stored = await loans.find_by_id(loan.loan_id)
        assert stored is not None and stored.user_id == "user-1"

    @pytest.mark.asyncio
    async def test_publishes_loan_request_event_after_persist(self) -> None:
        users = InMemoryUserRepository()
        await users.save(User(user_id="user-1", name="Alice", email="a@example.com"))
        loans = InMemoryLoanRepository()
        events = InMemoryEventPublisher()

        loan = await make_use_case(users, loans, events)("user-1", "978-3")

        assert events.events == [
            {
                "type": "loan_request",
                "loan_id": loan.loan_id,
                "user_id": "user-1",
                "isbn": "978-3",
            }
        ]

    @pytest.mark.asyncio
    async def test_two_borrows_get_different_loan_ids(self) -> None:
        users = InMemoryUserRepository()
        await users.save(User(user_id="user-1", name="Alice", email="a@example.com"))
        loans = InMemoryLoanRepository()
        events = InMemoryEventPublisher()
        use_case = make_use_case(users, loans, events)

        first = await use_case("user-1", "978-3")
        second = await use_case("user-1", "978-3")

        assert first.loan_id != second.loan_id
        assert await loans.count() == 2

    @pytest.mark.asyncio
    async def test_unknown_isbn_is_accepted(self) -> None:
        users = InMemoryUserRepository()
        await users.save(User(user_id="user-1", name="Alice", email="a@example.com"))
        loans = InMemoryLoanRepository()
        events = InMemoryEventPublisher()

        loan = await make_use_case(users, loans, events)("user-1", "not-a-real-isbn")

        assert loan.isbn == "not-a-real-isbn"
        assert loan.status == LoanStatus.PENDING


class TestBorrowBookRejection:
    @pytest.mark.parametrize("user_id", ["", "   "])
    @pytest.mark.asyncio
    async def test_blank_user_id_raises_and_persists_nothing(self, user_id: str) -> None:
        users = InMemoryUserRepository()
        loans = InMemoryLoanRepository()
        events = InMemoryEventPublisher()

        with pytest.raises(InvalidBorrowInput):
            await make_use_case(users, loans, events)(user_id, "978-3")

        assert await loans.count() == 0
        assert events.events == []

    @pytest.mark.parametrize("isbn", ["", "   "])
    @pytest.mark.asyncio
    async def test_blank_isbn_raises_and_persists_nothing(self, isbn: str) -> None:
        users = InMemoryUserRepository()
        await users.save(User(user_id="user-1", name="Alice", email="a@example.com"))
        loans = InMemoryLoanRepository()
        events = InMemoryEventPublisher()

        with pytest.raises(InvalidBorrowInput):
            await make_use_case(users, loans, events)("user-1", isbn)

        assert await loans.count() == 0
        assert events.events == []

    @pytest.mark.asyncio
    async def test_unknown_user_raises_and_persists_nothing(self) -> None:
        loans = InMemoryLoanRepository()
        events = InMemoryEventPublisher()

        with pytest.raises(UnknownUser):
            await make_use_case(InMemoryUserRepository(), loans, events)("user-missing", "978-3")

        assert await loans.count() == 0
        assert events.events == []
