"""API-layer unit tests for GET /books/{isbn}/availability (CAT-2), with a fake repository."""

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


class TestCheckBookAvailability:
    @pytest.mark.asyncio
    async def test_returns_exactly_isbn_and_available_count(
        self, api_with_book: ApiContext
    ) -> None:
        response = await api_with_book.client.get("/books/9783161484100/availability")
        assert response.status_code == 200
        assert response.json() == {"isbn": "9783161484100", "available_count": 5}

    @pytest.mark.asyncio
    async def test_hyphenated_path_isbn_is_normalized_in_response(
        self, api_with_book: ApiContext
    ) -> None:
        response = await api_with_book.client.get("/books/978-3-16-148410-0/availability")
        assert response.status_code == 200
        assert response.json() == {"isbn": "9783161484100", "available_count": 5}

    @pytest.mark.asyncio
    async def test_zero_stock_returns_200_with_zero(self) -> None:
        repo = FakeRepository()
        await repo.save(
            Book(
                isbn=Isbn13("978-3-16-148410-0"),
                title="The Hobbit",
                author="J.R.R. Tolkien",
                genre="Fantasy",
                stock=0,
            )
        )
        transport = httpx.ASGITransport(app=create_app(repo))
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/books/9783161484100/availability")
        assert response.status_code == 200
        assert response.json() == {"isbn": "9783161484100", "available_count": 0}

    @pytest.mark.asyncio
    async def test_valid_isbn_without_book_returns_404(self, api_with_book: ApiContext) -> None:
        response = await api_with_book.client.get("/books/978-3-16-148412-4/availability")
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_invalid_path_isbns_return_404(self, api_with_book: ApiContext) -> None:
        for bad in ("12345", "978-3-16-148410-1", "978-3-16-148410"):
            response = await api_with_book.client.get(f"/books/{bad}/availability")
            assert response.status_code == 404, f"expected 404 for {bad}"
