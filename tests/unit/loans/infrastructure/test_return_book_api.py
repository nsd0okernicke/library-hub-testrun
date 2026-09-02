"""API-layer unit tests for POST /loans/{loan_id}/return (LOAN-4), with fake ports."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

import httpx
import pytest

from loans.domain.loan import Loan, LoanStatus
from loans.infrastructure.api.main import create_app
from loans.infrastructure.events import InMemoryEventPublisher
from tests.unit.loans.infrastructure.fakes import InMemoryLoanRepository as FakeLoanRepository
from tests.unit.loans.infrastructure.fakes import InMemoryUserRepository as FakeUserRepository

DUE_DATE = "2026-10-01T00:00:00+00:00"
LOAN_RESPONSE_FIELDS = {"loan_id", "user_id", "isbn", "status", "due_date"}


@pytest.fixture()
async def loans_repo() -> FakeLoanRepository:
    return FakeLoanRepository()


@dataclass
class ApiContext:
    """Holds the loans API test client, its fake loan repository and events."""

    client: httpx.AsyncClient
    loans: FakeLoanRepository = field(repr=False)
    events: InMemoryEventPublisher = field(repr=False)


@pytest.fixture()
async def api(loans_repo: FakeLoanRepository):
    events = InMemoryEventPublisher()
    app = create_app(FakeUserRepository(), loans_repo, events, due_date_term_days=28)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield ApiContext(client=client, loans=loans_repo, events=events)


async def seed(
    loans: FakeLoanRepository,
    loan_id: str,
    status: LoanStatus,
    due_date: str | None = None,
) -> None:
    loan = Loan(loan_id=loan_id, user_id="user-1001", isbn="978-3-16-148410-0", status=status)
    if due_date is not None:
        loan.due_date = datetime.fromisoformat(due_date)
    await loans.save(loan)


class TestReturnActiveLoan:
    @pytest.mark.asyncio
    async def test_active_loan_returns_200_with_returned_status(self, api) -> None:
        await seed(api.loans, "loan-2001", LoanStatus.ACTIVE, due_date=DUE_DATE)

        response = await api.client.post("/loans/loan-2001/return")

        assert response.status_code == 200
        body = response.json()
        assert body == {
            "loan_id": "loan-2001",
            "user_id": "user-1001",
            "isbn": "978-3-16-148410-0",
            "status": "RETURNED",
            "due_date": DUE_DATE,
        }

    @pytest.mark.asyncio
    async def test_response_contains_exactly_the_five_fields(self, api) -> None:
        await seed(api.loans, "loan-2001", LoanStatus.ACTIVE, due_date=DUE_DATE)

        response = await api.client.post("/loans/loan-2001/return")

        assert set(response.json().keys()) == LOAN_RESPONSE_FIELDS

    @pytest.mark.asyncio
    async def test_due_date_is_the_one_the_loan_carried_as_active(self, api) -> None:
        await seed(api.loans, "loan-2001", LoanStatus.ACTIVE, due_date=DUE_DATE)

        response = await api.client.post("/loans/loan-2001/return")

        assert response.json()["due_date"] == DUE_DATE
        stored = await api.loans.find_by_id("loan-2001")
        assert stored is not None
        assert stored.due_date.isoformat() == response.json()["due_date"]

    @pytest.mark.asyncio
    async def test_past_due_date_is_returned_like_a_future_one(self, api) -> None:
        past = "2020-01-02T00:00:00+00:00"
        await seed(api.loans, "loan-2002", LoanStatus.ACTIVE, due_date=past)

        response = await api.client.post("/loans/loan-2002/return")

        assert response.status_code == 200
        assert response.json()["status"] == "RETURNED"
        assert response.json()["due_date"] == past

    @pytest.mark.asyncio
    async def test_loan_record_persisted_as_returned(self, api) -> None:
        await seed(api.loans, "loan-2001", LoanStatus.ACTIVE, due_date=DUE_DATE)

        await api.client.post("/loans/loan-2001/return")

        stored = await api.loans.find_by_id("loan-2001")
        assert stored is not None and stored.status is LoanStatus.RETURNED

    @pytest.mark.asyncio
    async def test_book_returned_event_published_with_loan_id_and_isbn(self, api) -> None:
        await seed(api.loans, "loan-2001", LoanStatus.ACTIVE, due_date=DUE_DATE)

        await api.client.post("/loans/loan-2001/return")

        assert api.events.book_returned_events("loan-2001") == [
            {"type": "book_returned", "loan_id": "loan-2001", "isbn": "978-3-16-148410-0"}
        ]


class TestReturnNonActiveLoan:
    @pytest.mark.parametrize(
        "status",
        [LoanStatus.PENDING, LoanStatus.REJECTED, LoanStatus.RETURNED],
    )
    @pytest.mark.asyncio
    async def test_non_active_loan_returns_409(self, api, status: LoanStatus) -> None:
        await seed(api.loans, "loan-3001", status)

        response = await api.client.post("/loans/loan-3001/return")

        assert response.status_code == 409

    @pytest.mark.parametrize(
        "status",
        [LoanStatus.PENDING, LoanStatus.REJECTED, LoanStatus.RETURNED],
    )
    @pytest.mark.asyncio
    async def test_non_active_loan_status_is_unchanged(self, api, status: LoanStatus) -> None:
        await seed(api.loans, "loan-3001", status)

        await api.client.post("/loans/loan-3001/return")

        stored = await api.loans.find_by_id("loan-3001")
        assert stored is not None and stored.status is status

    @pytest.mark.asyncio
    async def test_rejection_publishes_no_book_returned_event(self, api) -> None:
        await seed(api.loans, "loan-3001", LoanStatus.PENDING)

        await api.client.post("/loans/loan-3001/return")

        assert api.events.events == []

    @pytest.mark.asyncio
    async def test_409_response_carries_no_loan_fields(self, api) -> None:
        await seed(api.loans, "loan-3001", LoanStatus.PENDING)

        response = await api.client.post("/loans/loan-3001/return")

        assert not (set(response.json().keys()) & LOAN_RESPONSE_FIELDS)


class TestReturnUnknownLoan:
    @pytest.mark.asyncio
    async def test_unknown_loan_id_returns_404(self, api) -> None:
        response = await api.client.post("/loans/loan-does-not-exist/return")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_404_response_carries_no_loan_fields(self, api) -> None:
        response = await api.client.post("/loans/loan-does-not-exist/return")
        body = response.json()
        assert not (set(body.keys()) & LOAN_RESPONSE_FIELDS)

    @pytest.mark.asyncio
    async def test_unknown_loan_publishes_no_event(self, api) -> None:
        await api.client.post("/loans/loan-does-not-exist/return")
        assert api.events.events == []
