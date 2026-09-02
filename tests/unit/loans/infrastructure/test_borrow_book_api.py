"""API-layer unit tests for POST /loans (LOAN-1), with fake ports."""

from __future__ import annotations

from dataclasses import dataclass, field

import httpx
import pytest

from loans.domain.user import User
from loans.infrastructure.api.main import create_app
from loans.infrastructure.events import InMemoryEventPublisher
from tests.unit.loans.infrastructure.fakes import (
    InMemoryLoanRepository as FakeLoanRepository,
)
from tests.unit.loans.infrastructure.fakes import (
    InMemoryUserRepository as FakeUserRepository,
)


@dataclass
class BorrowApiContext:
    """Holds the loans API test client and its backing fakes."""

    client: httpx.AsyncClient
    users: FakeUserRepository = field(repr=False)
    loans: FakeLoanRepository = field(repr=False)
    events: InMemoryEventPublisher = field(repr=False)


@pytest.fixture()
async def api() -> BorrowApiContext:
    users = FakeUserRepository()
    loans = FakeLoanRepository()
    events = InMemoryEventPublisher()
    transport = httpx.ASGITransport(app=create_app(users, loans, events, due_date_term_days=28))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield BorrowApiContext(client=client, users=users, loans=loans, events=events)


async def add_user(api: BorrowApiContext, user_id: str = "user-1") -> None:
    await api.users.save(User(user_id=user_id, name="Alice", email="a@example.com"))


class TestPostLoansSuccess:
    @pytest.mark.asyncio
    async def test_returns_202_with_pending_loan(self, api: BorrowApiContext) -> None:
        await add_user(api)
        response = await api.client.post("/loans", json={"user_id": "user-1", "isbn": "978-3"})
        assert response.status_code == 202
        body = response.json()
        assert body["user_id"] == "user-1"
        assert body["isbn"] == "978-3"
        assert body["status"] == "PENDING"

    @pytest.mark.asyncio
    async def test_response_has_exactly_four_fields(self, api: BorrowApiContext) -> None:
        await add_user(api)
        response = await api.client.post("/loans", json={"user_id": "user-1", "isbn": "978-3"})
        assert set(response.json().keys()) == {"loan_id", "user_id", "isbn", "status"}

    @pytest.mark.asyncio
    async def test_loan_id_is_generated_and_unique(self, api: BorrowApiContext) -> None:
        await add_user(api)
        first = await api.client.post("/loans", json={"user_id": "user-1", "isbn": "978-3"})
        second = await api.client.post("/loans", json={"user_id": "user-1", "isbn": "978-3"})
        assert first.status_code == 202 and second.status_code == 202
        assert first.json()["loan_id"] != second.json()["loan_id"]
        assert await api.loans.count() == 2

    @pytest.mark.asyncio
    async def test_publishes_loan_request_event(self, api: BorrowApiContext) -> None:
        await add_user(api)
        response = await api.client.post("/loans", json={"user_id": "user-1", "isbn": "978-3"})
        loan_id = response.json()["loan_id"]
        assert api.events.loan_request_events(loan_id) == [
            {"type": "loan_request", "loan_id": loan_id, "user_id": "user-1", "isbn": "978-3"}
        ]


class TestPostLoansRejection:
    @pytest.mark.asyncio
    async def test_unknown_user_returns_404_and_persists_nothing(self, api) -> None:
        response = await api.client.post(
            "/loans", json={"user_id": "user-missing", "isbn": "978-3"}
        )
        assert response.status_code == 404
        assert await api.loans.count() == 0
        assert api.events.events == []

    @pytest.mark.asyncio
    async def test_missing_user_id_returns_400(self, api: BorrowApiContext) -> None:
        await add_user(api)
        response = await api.client.post("/loans", json={"isbn": "978-3"})
        assert response.status_code == 400
        assert await api.loans.count() == 0

    @pytest.mark.parametrize("user_id", ["", "   "])
    @pytest.mark.asyncio
    async def test_blank_user_id_returns_400(self, api: BorrowApiContext, user_id: str) -> None:
        await add_user(api)
        response = await api.client.post("/loans", json={"user_id": user_id, "isbn": "978-3"})
        assert response.status_code == 400
        assert await api.loans.count() == 0

    @pytest.mark.asyncio
    async def test_missing_isbn_returns_400(self, api: BorrowApiContext) -> None:
        await add_user(api)
        response = await api.client.post("/loans", json={"user_id": "user-1"})
        assert response.status_code == 400
        assert await api.loans.count() == 0

    @pytest.mark.parametrize("isbn", ["", "   "])
    @pytest.mark.asyncio
    async def test_blank_isbn_returns_400(self, api: BorrowApiContext, isbn: str) -> None:
        await add_user(api)
        response = await api.client.post("/loans", json={"user_id": "user-1", "isbn": isbn})
        assert response.status_code == 400
        assert await api.loans.count() == 0
