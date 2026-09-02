"""API-layer wiring tests for the BookReturned handler (CAT-4).

The handler is the entry point a broker consumer calls when a
BookReturned event arrives; these tests check how it is (not) wired into
the FastAPI app factory.
"""

from __future__ import annotations

import httpx
import pytest

from catalog.application.book_returned import ReturnStatus
from catalog.domain.book import Book
from catalog.domain.isbn import Isbn13
from catalog.infrastructure.api.main import create_app
from tests.unit.catalog.infrastructure.fakes import (
    InMemoryBookRepository as FakeRepository,
)
from tests.unit.catalog.infrastructure.fakes import (
    InMemoryProcessedLoanIdRepository as FakeLoanIds,
)


@pytest.fixture()
async def api():
    """The app wired to fake ports, plus the fakes themselves."""
    repo = FakeRepository()
    loan_ids = FakeLoanIds()
    app = create_app(repo, loan_ids)
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield app, client, repo, loan_ids


@pytest.mark.asyncio
async def test_app_exposes_book_returned_handler_when_wired(api) -> None:
    app, _client, repo, _loan_ids = api
    handler = app.state.book_returned
    assert handler is not None

    await repo.save(
        Book(
            isbn=Isbn13("978-3-16-148410-0"),
            title="Dune",
            author="Frank Herbert",
            genre="Science Fiction",
            stock=0,
        )
    )
    assert await handler("978-3-16-148410-0", "loan-r-1") is ReturnStatus.APPLIED
    found = await repo.find_by_isbn(Isbn13("9783161484100"))
    assert found is not None and found.stock == 1


@pytest.mark.asyncio
async def test_handler_is_none_without_loan_returns_port() -> None:
    app = create_app(FakeRepository())
    assert app.state.book_returned is None


@pytest.mark.asyncio
async def test_http_routes_still_work_when_handler_wired(api) -> None:
    _app, client, _repo, _loan_ids = api
    response = await client.post(
        "/books",
        json={
            "isbn": "978-3-16-148410-0",
            "title": "Dune",
            "author": "Frank Herbert",
            "genre": "Science Fiction",
            "initial_stock": 2,
        },
    )
    assert response.status_code == 201
    assert response.json()["stock"] == 2
