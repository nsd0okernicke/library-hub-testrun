"""API-layer unit tests for POST /users (LOAN-0), with a fake repository."""

from __future__ import annotations

import httpx
import pytest

from loans.infrastructure.api.main import create_app
from tests.unit.loans.infrastructure.fakes import (
    InMemoryUserRepository as FakeRepository,
)
from tests.unit.loans.infrastructure.fakes import (
    LoanApiContext,
)


@pytest.fixture()
async def api() -> LoanApiContext:
    repo = FakeRepository()
    transport = httpx.ASGITransport(app=create_app(repo))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield LoanApiContext(client=client, repo=repo)


def payload(name: str | None = "Bob", email: str | None = "bob@example.com") -> dict[str, object]:
    body: dict[str, object] = {}
    if name is not None:
        body["name"] = name
    if email is not None:
        body["email"] = email
    return body


class TestPostUsersSuccess:
    @pytest.mark.asyncio
    async def test_creates_user_with_201(self, api: LoanApiContext) -> None:
        response = await api.client.post("/users", json=payload())
        assert response.status_code == 201
        body = response.json()
        assert body["name"] == "Bob"
        assert body["email"] == "bob@example.com"

    @pytest.mark.asyncio
    async def test_response_has_exactly_three_fields(self, api: LoanApiContext) -> None:
        response = await api.client.post("/users", json=payload())
        assert set(response.json().keys()) == {"user_id", "name", "email"}

    @pytest.mark.asyncio
    async def test_user_id_is_a_nonempty_string(self, api: LoanApiContext) -> None:
        response = await api.client.post("/users", json=payload())
        user_id = response.json()["user_id"]
        assert isinstance(user_id, str) and user_id

    @pytest.mark.asyncio
    async def test_email_case_is_preserved_in_the_response(self, api: LoanApiContext) -> None:
        response = await api.client.post("/users", json=payload(email="Bob@Example.COM"))
        assert response.json()["email"] == "Bob@Example.COM"


class TestPostUsersRejection:
    @pytest.mark.asyncio
    async def test_duplicate_email_returns_409_and_persists_nothing(
        self, api: LoanApiContext
    ) -> None:
        await api.client.post("/users", json=payload(name="Alice", email="alice@example.com"))
        response = await api.client.post(
            "/users", json=payload(name="Bob", email="ALICE@example.com")
        )
        assert response.status_code == 409
        assert await api.repo.count() == 1
        assert await api.repo.find_by_name("Bob") == []

    @pytest.mark.parametrize("name", ["", "   "])
    @pytest.mark.asyncio
    async def test_invalid_name_returns_400(self, api: LoanApiContext, name: str) -> None:
        response = await api.client.post("/users", json=payload(name=name))
        assert response.status_code == 400
        assert await api.repo.count() == 0

    @pytest.mark.asyncio
    async def test_missing_name_returns_400(self, api: LoanApiContext) -> None:
        response = await api.client.post("/users", json=payload(name=None))
        assert response.status_code == 400
        assert await api.repo.count() == 0

    @pytest.mark.parametrize("email", ["", "not-an-email", "bob@", "@example.com", "bob@@x.com"])
    @pytest.mark.asyncio
    async def test_invalid_email_returns_400(self, api: LoanApiContext, email: str) -> None:
        response = await api.client.post("/users", json=payload(email=email))
        assert response.status_code == 400
        assert await api.repo.count() == 0

    @pytest.mark.asyncio
    async def test_missing_email_returns_400(self, api: LoanApiContext) -> None:
        response = await api.client.post("/users", json=payload(email=None))
        assert response.status_code == 400
        assert await api.repo.count() == 0
