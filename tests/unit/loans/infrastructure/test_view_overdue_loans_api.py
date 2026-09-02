"""API-layer unit tests for GET /loans/overdue (LOAN-5), with fake ports."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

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

NOW = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
ENTRY_FIELDS = {"loan_id", "user_id", "isbn", "status", "due_date"}


def _active(loan_id: str, user_id: str, due_date: datetime) -> Loan:
    return Loan(
        loan_id=loan_id,
        user_id=user_id,
        isbn="978-3",
        status=LoanStatus.ACTIVE,
        due_date=due_date,
    )


@pytest.fixture()
async def loans_repo() -> FakeLoanRepository:
    repo = FakeLoanRepository()
    await repo.save(_active("loan-1", "user-1001", NOW - timedelta(days=3)))
    await repo.save(_active("loan-2", "user-2002", NOW - timedelta(days=1)))
    await repo.save(_active("loan-3", "user-1001", NOW + timedelta(days=5)))
    await repo.save(
        Loan(
            loan_id="loan-4",
            user_id="user-1001",
            isbn="978-4",
            status=LoanStatus.RETURNED,
            due_date=NOW - timedelta(days=2),
        )
    )
    return repo


@dataclass
class ApiContext:
    """Holds the loans API test client and its backing fake loan repository."""

    client: httpx.AsyncClient
    loans: FakeLoanRepository = field(repr=False)


@pytest.fixture()
async def api(loans_repo: FakeLoanRepository):
    app = create_app(
        FakeUserRepository(),
        loans_repo,
        InMemoryEventPublisher(),
        due_date_term_days=28,
        clock=lambda: NOW,
    )
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield ApiContext(client=client, loans=loans_repo)


class TestViewOverdueLoansApi:
    @pytest.mark.asyncio
    async def test_lists_overdue_loans_across_all_users(self, api: ApiContext) -> None:
        response = await api.client.get("/loans/overdue")
        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 2
        assert body["page"] == 1
        assert body["page_size"] == 20
        assert [e["loan_id"] for e in body["results"]] == ["loan-1", "loan-2"]

    @pytest.mark.asyncio
    async def test_entries_carry_exactly_the_five_fields(self, api: ApiContext) -> None:
        response = await api.client.get("/loans/overdue")
        (entry,) = (e for e in response.json()["results"] if e["loan_id"] == "loan-1")
        assert set(entry.keys()) == ENTRY_FIELDS
        assert entry["user_id"] == "user-1001"
        assert entry["isbn"] == "978-3"
        assert entry["status"] == "ACTIVE"
        datetime.fromisoformat(entry["due_date"])

    @pytest.mark.asyncio
    async def test_no_overdue_loans_yields_200_empty(self) -> None:
        repo = FakeLoanRepository()
        await repo.save(_active("loan-1", "user-1001", NOW + timedelta(days=5)))
        app = create_app(FakeUserRepository(), repo, InMemoryEventPublisher(), clock=lambda: NOW)
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/loans/overdue")
        assert response.status_code == 200
        assert response.json() == {"total": 0, "page": 1, "page_size": 20, "results": []}

    @pytest.mark.asyncio
    async def test_pagination_params_are_applied(self, api: ApiContext) -> None:
        response = await api.client.get("/loans/overdue", params={"page": 2, "page_size": 1})
        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 2
        assert body["page"] == 2
        assert body["page_size"] == 1
        assert [e["loan_id"] for e in body["results"]] == ["loan-2"]

    @pytest.mark.asyncio
    async def test_page_beyond_last_page_is_empty_with_full_total(self, api: ApiContext) -> None:
        response = await api.client.get("/loans/overdue", params={"page": 5, "page_size": 2})
        body = response.json()
        assert body["total"] == 2
        assert body["results"] == []

    @pytest.mark.asyncio
    @pytest.mark.parametrize(("page", "page_size"), [(0, 10), (1, 0), (1, 101)])
    async def test_invalid_pagination_returns_400(
        self, api: ApiContext, page: int, page_size: int
    ) -> None:
        response = await api.client.get(
            "/loans/overdue", params={"page": page, "page_size": page_size}
        )
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_max_page_size_accepted(self, api: ApiContext) -> None:
        response = await api.client.get("/loans/overdue", params={"page": 1, "page_size": 100})
        assert response.status_code == 200
        assert response.json()["page_size"] == 100

    @pytest.mark.asyncio
    async def test_overdue_route_does_not_shadow_loan_id_route(self, api: ApiContext) -> None:
        response = await api.client.get("/loans/loan-1")
        assert response.status_code == 200
        assert response.json()["loan_id"] == "loan-1"
