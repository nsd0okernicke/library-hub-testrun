"""API-layer unit tests for POST /books/{isbn}/stock (CAT-6), with a fake repository."""

from __future__ import annotations

import httpx
import pytest

from catalog.domain.book import Book
from catalog.domain.isbn import Isbn13
from catalog.infrastructure.api.main import create_app
from tests.unit.catalog.infrastructure.fakes import (
    ApiContext,
)
from tests.unit.catalog.infrastructure.fakes import (
    InMemoryBookRepository as FakeRepository,
)


@pytest.fixture()
async def api_with_book() -> ApiContext:
    repo = FakeRepository()
    await repo.save(
        Book(
            isbn=Isbn13("978-3-16-148410-0"),
            title="Dune",
            author="Frank Herbert",
            genre="Science Fiction",
            stock=3,
        )
    )
    transport = httpx.ASGITransport(app=create_app(repo))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield ApiContext(client=client, repo=repo)


class TestAddStock:
    @pytest.mark.asyncio
    async def test_returns_200_with_exactly_isbn_and_available_count(
        self, api_with_book: ApiContext
    ) -> None:
        response = await api_with_book.client.post(
            "/books/978-3-16-148410-0/stock", json={"count": 2}
        )
        assert response.status_code == 200
        body = response.json()
        assert body == {"isbn": "9783161484100", "available_count": 5}

    @pytest.mark.asyncio
    async def test_unhyphenated_path_isbn_matches_hyphenated_catalog_entry(
        self, api_with_book: ApiContext
    ) -> None:
        response = await api_with_book.client.post("/books/9783161484100/stock", json={"count": 3})
        assert response.status_code == 200
        assert response.json() == {"isbn": "9783161484100", "available_count": 6}

    @pytest.mark.asyncio
    @pytest.mark.parametrize("count", [0, -2, None, "3", 1.5, True])
    async def test_invalid_count_returns_400_and_changes_no_stock(
        self, api_with_book: ApiContext, count: object
    ) -> None:
        payload: dict[str, object] = {} if count is None else {"count": count}
        response = await api_with_book.client.post("/books/978-3-16-148410-0/stock", json=payload)
        assert response.status_code == 400, f"expected 400 for count={count!r}"
        book = await api_with_book.repo.find_by_isbn(Isbn13("9783161484100"))
        assert book is not None and book.stock == 3

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "isbn",
        ["12345", "978-3-16-148410-1", "978-3-16-148410"],
    )
    async def test_invalid_isbn_returns_400(self, api_with_book: ApiContext, isbn: str) -> None:
        response = await api_with_book.client.post(f"/books/{isbn}/stock", json={"count": 1})
        assert response.status_code == 400, f"expected 400 for {isbn}"

    @pytest.mark.asyncio
    async def test_unknown_valid_isbn_returns_404_and_creates_no_book(
        self, api_with_book: ApiContext
    ) -> None:
        response = await api_with_book.client.post(
            "/books/978-3-16-148412-4/stock", json={"count": 2}
        )
        assert response.status_code == 404
        assert await api_with_book.repo.find_by_isbn(Isbn13("978-3-16-148412-4")) is None
