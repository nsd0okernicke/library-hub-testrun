"""API-layer unit tests for GET /books (CAT-1 search), with a fake repository."""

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

BOOKS = (
    ("978-3-16-148410-0", "Dune", "Frank Herbert", "Science Fiction", 7),
    ("978-3-16-148411-7", "Emma", "Jane Austen", "Novel", 1),
    ("978-3-16-148412-4", "Sapiens", "Y. N. Harari", "Non-fiction", 4),
    ("978-3-16-148413-1", "The Hobbit", "J.R.R. Tolkien", "Fantasy", 5),
)


@pytest.fixture()
async def api() -> ApiContext:
    repo = FakeRepository()
    for isbn, title, author, genre, stock in BOOKS:
        await repo.save(
            Book(isbn=Isbn13(isbn), title=title, author=author, genre=genre, stock=stock)
        )
    transport = httpx.ASGITransport(app=create_app(repo))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield ApiContext(client=client, repo=repo)


class TestSearchBooks:
    @pytest.mark.asyncio
    async def test_no_filters_returns_all_books_with_defaults(self, api: ApiContext) -> None:
        response = await api.client.get("/books")
        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 4
        assert body["page"] == 1
        assert body["page_size"] == 20
        assert [e["title"] for e in body["results"]] == [
            "Dune",
            "Emma",
            "Sapiens",
            "The Hobbit",
        ]

    @pytest.mark.asyncio
    async def test_each_result_entry_has_full_metadata_and_stock(self, api: ApiContext) -> None:
        response = await api.client.get("/books", params={"title": "Dune"})
        assert response.status_code == 200
        (entry,) = response.json()["results"]
        assert entry == {
            "isbn": "9783161484100",
            "title": "Dune",
            "author": "Frank Herbert",
            "genre": "Science Fiction",
            "description": "",
            "stock": 7,
        }

    @pytest.mark.asyncio
    async def test_title_filter_is_case_insensitive_substring(self, api: ApiContext) -> None:
        response = await api.client.get("/books", params={"title": "hobbIT"})
        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 1
        assert [e["title"] for e in body["results"]] == ["The Hobbit"]

    @pytest.mark.asyncio
    async def test_multiple_filters_combine_with_and(self, api: ApiContext) -> None:
        response = await api.client.get("/books", params={"title": "Dune", "genre": "Fantasy"})
        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 0
        assert body["results"] == []

    @pytest.mark.asyncio
    async def test_pagination_reports_the_page_used(self, api: ApiContext) -> None:
        response = await api.client.get("/books", params={"page": 2, "page_size": 2})
        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 4
        assert body["page"] == 2
        assert body["page_size"] == 2
        assert [e["title"] for e in body["results"]] == ["Sapiens", "The Hobbit"]

    @pytest.mark.asyncio
    async def test_page_beyond_last_match_returns_empty_results(self, api: ApiContext) -> None:
        response = await api.client.get("/books", params={"page": 3, "page_size": 2})
        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 4
        assert body["results"] == []

    @pytest.mark.asyncio
    async def test_empty_filter_string_matches_everything(self, api: ApiContext) -> None:
        response = await api.client.get("/books", params={"title": ""})
        assert response.status_code == 200
        assert response.json()["total"] == 4

    @pytest.mark.asyncio
    @pytest.mark.parametrize(("page", "page_size"), [(0, 10), (1, 0), (1, 101), (-1, 5)])
    async def test_invalid_pagination_returns_400(
        self, api: ApiContext, page: int, page_size: int
    ) -> None:
        response = await api.client.get("/books", params={"page": page, "page_size": page_size})
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_search_on_empty_catalog(self) -> None:
        repo = FakeRepository()
        transport = httpx.ASGITransport(app=create_app(repo))
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/books")
        assert response.status_code == 200
        body = response.json()
        assert body == {"total": 0, "page": 1, "page_size": 20, "results": []}
