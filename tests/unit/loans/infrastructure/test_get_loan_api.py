"""API-layer unit tests for GET /loans/{loan_id} (LOAN-2), with fake ports."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

import httpx
import pytest

from loans.domain.loan import Loan, LoanStatus
from loans.infrastructure.api.main import create_app
from loans.infrastructure.events import InMemoryEventPublisher
from tests.unit.loans.infrastructure.fakes import (
    InMemoryLoanRepository as FakeLoanRepository,
)
from tests.unit.loans.infrastructure.fakes import (
    InMemoryUserRepository as FakeUserRepository,
)

DUE_DATE = "2026-10-01T00:00:00+00:00"


@pytest.fixture()
async def loans_repo() -> FakeLoanRepository:
    return FakeLoanRepository()


@dataclass
class ApiContext:
    """Holds the loans API test client and its backing fake loan repository."""

    client: httpx.AsyncClient
    loans: FakeLoanRepository = field(repr=False)


@pytest.fixture()
async def api(loans_repo: FakeLoanRepository):
    app = create_app(
        FakeUserRepository(), loans_repo, InMemoryEventPublisher(), due_date_term_days=28
    )
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield ApiContext(client=client, loans=loans_repo)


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


class TestGetLoanById:
    @pytest.mark.asyncio
    async def test_pending_loan_returns_200_with_all_five_fields(self, api) -> None:
        await seed(api.loans, "loan-0001", LoanStatus.PENDING)

        response = await api.client.get("/loans/loan-0001")

        assert response.status_code == 200
        body = response.json()
        assert body == {
            "loan_id": "loan-0001",
            "user_id": "user-1001",
            "isbn": "978-3-16-148410-0",
            "status": "PENDING",
            "due_date": None,
        }

    @pytest.mark.asyncio
    async def test_response_contains_exactly_the_five_fields(self, api) -> None:
        await seed(api.loans, "loan-0001", LoanStatus.PENDING)

        response = await api.client.get("/loans/loan-0001")

        assert set(response.json().keys()) == {"loan_id", "user_id", "isbn", "status", "due_date"}

    @pytest.mark.asyncio
    async def test_active_loan_carries_an_iso_due_date(self, api) -> None:
        await seed(api.loans, "loan-0002", LoanStatus.ACTIVE, due_date=DUE_DATE)

        response = await api.client.get("/loans/loan-0002")

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "ACTIVE"
        assert body["due_date"] == DUE_DATE

    @pytest.mark.asyncio
    async def test_rejected_loan_has_no_due_date(self, api) -> None:
        await seed(api.loans, "loan-0003", LoanStatus.REJECTED)

        response = await api.client.get("/loans/loan-0003")

        assert response.status_code == 200
        assert response.json()["due_date"] is None

    @pytest.mark.asyncio
    async def test_reflects_state_of_the_current_loan_record(self, api) -> None:
        """A later mutation of the same loan must be visible to the next request."""
        await seed(api.loans, "loan-0001", LoanStatus.PENDING)
        loan = await api.loans.find_by_id("loan-0001")
        assert loan is not None
        loan.activate(datetime.fromisoformat(DUE_DATE))
        await api.loans.save(loan)

        response = await api.client.get("/loans/loan-0001")

        assert response.json()["status"] == "ACTIVE"


class TestGetLoanByIdRejection:
    @pytest.mark.asyncio
    async def test_unknown_loan_id_returns_404(self, api) -> None:
        response = await api.client.get("/loans/loan-does-not-exist")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_404_response_carries_no_loan_fields(self, api) -> None:
        response = await api.client.get("/loans/loan-does-not-exist")
        body = response.json()
        assert not (set(body.keys()) & {"loan_id", "user_id", "isbn", "status", "due_date"})
