"""API-layer unit tests for GET /loans?user_id (LOAN-3), with fake ports."""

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

TS = datetime(2026, 1, 1, 9, 0, tzinfo=timezone.utc)
ENTRY_FIELDS = {"loan_id", "user_id", "isbn", "status", "due_date"}


@pytest.fixture()
async def loans_repo() -> FakeLoanRepository:
    repo = FakeLoanRepository()
    for loan_id, created in (("loan-1", 0), ("loan-2", 1), ("loan-3", 2)):
        await repo.save(
            Loan(
                loan_id=loan_id,
                user_id="user-1001",
                isbn="978-3",
                created_at=TS + timedelta(days=created),
            )
        )
    await repo.save(
        Loan(loan_id="loan-9", user_id="user-2002", isbn="978-4", created_at=TS + timedelta(days=3))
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
        FakeUserRepository(), loans_repo, InMemoryEventPublisher(), due_date_term_days=28
    )
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield ApiContext(client=client, loans=loans_repo)


class TestListUserLoans:
    @pytest.mark.asyncio
    async def test_returns_only_the_users_loans_newest_first(self, api: ApiContext) -> None:
        response = await api.client.get("/loans", params={"user_id": "user-1001"})
        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 3
        assert body["page"] == 1
        assert body["page_size"] == 20
        assert [e["loan_id"] for e in body["results"]] == ["loan-3", "loan-2", "loan-1"]

    @pytest.mark.asyncio
    async def test_entries_carry_exactly_the_five_fields(self, api: ApiContext) -> None:
        response = await api.client.get("/loans", params={"user_id": "user-1001"})
        (entry,) = (e for e in response.json()["results"] if e["loan_id"] == "loan-1")
        assert set(entry.keys()) == ENTRY_FIELDS
        assert entry["user_id"] == "user-1001"
        assert entry["isbn"] == "978-3"
        assert entry["status"] == "PENDING"
        assert entry["due_date"] is None

    @pytest.mark.asyncio
    async def test_active_loan_entry_carries_iso_due_date(self, api: ApiContext) -> None:
        await api.loans.save(
            Loan(
                loan_id="loan-active",
                user_id="user-1001",
                isbn="978-5",
                status=LoanStatus.ACTIVE,
                due_date=TS + timedelta(days=28),
                created_at=TS + timedelta(days=10),
            )
        )
        response = await api.client.get("/loans", params={"user_id": "user-1001"})
        (entry,) = (e for e in response.json()["results"] if e["loan_id"] == "loan-active")
        assert entry["status"] == "ACTIVE"
        assert entry["due_date"] is not None
        datetime.fromisoformat(entry["due_date"])

    @pytest.mark.asyncio
    async def test_user_without_loans_gets_200_empty(self, api: ApiContext) -> None:
        response = await api.client.get("/loans", params={"user_id": "user-9999"})
        assert response.status_code == 200
        assert response.json() == {"total": 0, "page": 1, "page_size": 20, "results": []}

    @pytest.mark.asyncio
    async def test_pagination_params_are_applied(self, api: ApiContext) -> None:
        response = await api.client.get(
            "/loans", params={"user_id": "user-1001", "page": 2, "page_size": 2}
        )
        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 3
        assert body["page"] == 2
        assert body["page_size"] == 2
        assert [e["loan_id"] for e in body["results"]] == ["loan-1"]

    @pytest.mark.asyncio
    async def test_page_beyond_last_page_is_empty_with_full_total(self, api: ApiContext) -> None:
        response = await api.client.get(
            "/loans", params={"user_id": "user-1001", "page": 3, "page_size": 2}
        )
        body = response.json()
        assert body["total"] == 3
        assert body["results"] == []

    @pytest.mark.asyncio
    async def test_missing_user_id_returns_400(self, api: ApiContext) -> None:
        response = await api.client.get("/loans")
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_blank_user_id_returns_400(self, api: ApiContext) -> None:
        response = await api.client.get("/loans", params={"user_id": "   "})
        assert response.status_code == 400

    @pytest.mark.asyncio
    @pytest.mark.parametrize(("page", "page_size"), [(0, 10), (1, 0), (1, 101)])
    async def test_invalid_pagination_returns_400(
        self, api: ApiContext, page: int, page_size: int
    ) -> None:
        response = await api.client.get(
            "/loans", params={"user_id": "user-1001", "page": page, "page_size": page_size}
        )
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_max_page_size_accepted(self, api: ApiContext) -> None:
        response = await api.client.get(
            "/loans", params={"user_id": "user-1001", "page": 1, "page_size": 100}
        )
        assert response.status_code == 200
        assert response.json()["page_size"] == 100
