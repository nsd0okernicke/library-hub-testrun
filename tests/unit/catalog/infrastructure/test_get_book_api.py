"""API-layer unit tests for GET /books/{isbn} (CAT-5), with a fake repository."""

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
            title="The Hobbit",
            author="J.R.R. Tolkien",
            genre="Fantasy",
            description="An epic quest",
            stock=5,
        )
    )
    transport = httpx.ASGITransport(app=create_app(repo))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield ApiContext(client=client, repo=repo)


class TestGetBook:
    @pytest.mark.asyncio
    async def test_returns_full_metadata_with_200(self, api_with_book: ApiContext) -> None:
        response = await api_with_book.client.get("/books/9783161484100")
        assert response.status_code == 200
        body = response.json()
        assert body == {
            "isbn": "9783161484100",
            "title": "The Hobbit",
            "author": "J.R.R. Tolkien",
            "genre": "Fantasy",
            "description": "An epic quest",
            "stock": 5,
        }

    @pytest.mark.asyncio
    async def test_hyphenated_path_isbn_is_normalized_in_response(
        self, api_with_book: ApiContext
    ) -> None:
        response = await api_with_book.client.get("/books/978-3-16-148410-0")
        assert response.status_code == 200
        assert response.json()["isbn"] == "9783161484100"

    @pytest.mark.asyncio
    async def test_missing_book_returns_404(self, api_with_book: ApiContext) -> None:
        response = await api_with_book.client.get("/books/9780134685991")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_invalid_path_isbns_return_404(self, api_with_book: ApiContext) -> None:
        for bad in ("12345", "978-3-16-148410-1", "978-3-16-148410"):
            response = await api_with_book.client.get(f"/books/{bad}")
            assert response.status_code == 404, f"expected 404 for {bad}"
