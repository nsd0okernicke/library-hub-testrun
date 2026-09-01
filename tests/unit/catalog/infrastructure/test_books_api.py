"""API-layer unit tests for POST /books (CAT-3), with a fake repository."""

from __future__ import annotations

from dataclasses import dataclass, field

import httpx
import pytest

from catalog.domain.book import Book
from catalog.domain.isbn import Isbn13
from catalog.domain.ports import BookRepository
from catalog.infrastructure.api.main import create_app


class FakeRepository(BookRepository):
    """In-memory BookRepository for API-layer unit tests."""

    def __init__(self) -> None:
        self._books: dict[str, Book] = {}

    async def save(self, book: Book) -> None:
        self._books[book.isbn.digits] = book

    async def find_by_isbn(self, isbn: Isbn13) -> Book | None:
        return self._books.get(isbn.digits)

    async def count(self) -> int:
        return len(self._books)


@dataclass
class ApiContext:
    """Holds the client and its backing fake repository for one test."""

    client: httpx.AsyncClient
    repo: FakeRepository = field(repr=False)


@pytest.fixture()
async def api() -> ApiContext:
    repo = FakeRepository()
    transport = httpx.ASGITransport(app=create_app(repo))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield ApiContext(client=client, repo=repo)


def payload(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "isbn": "978-3-16-148410-0",
        "title": "The Hobbit",
        "author": "J.R.R. Tolkien",
        "genre": "Fantasy",
        "initial_stock": 3,
    }
    base.update(overrides)
    return base


class TestPostBooks:
    @pytest.mark.asyncio
    async def test_creates_book_with_201(self, api: ApiContext) -> None:
        response = await api.client.post("/books", json=payload())
        assert response.status_code == 201
        body = response.json()
        assert body["isbn"] == "9783161484100"
        assert body["title"] == "The Hobbit"
        assert body["stock"] == 3

    @pytest.mark.asyncio
    async def test_description_defaults_to_empty(self, api: ApiContext) -> None:
        response = await api.client.post(
            "/books",
            json=payload(
                isbn="978-3-16-148412-4", title="Emma", author="Jane Austen", genre="Novel"
            ),
        )
        assert response.status_code == 201
        assert response.json()["description"] == ""

    @pytest.mark.asyncio
    async def test_zero_stock_is_accepted(self, api: ApiContext) -> None:
        response = await api.client.post(
            "/books",
            json=payload(isbn="978-0-13-468599-1", initial_stock=0),
        )
        assert response.status_code == 201
        assert response.json()["stock"] == 0

    @pytest.mark.asyncio
    async def test_duplicate_isbn_returns_409(self, api: ApiContext) -> None:
        assert (await api.client.post("/books", json=payload())).status_code == 201
        response = await api.client.post("/books", json=payload(initial_stock=2))
        assert response.status_code == 409

    @pytest.mark.asyncio
    async def test_invalid_isbn_returns_400(self, api: ApiContext) -> None:
        response = await api.client.post("/books", json=payload(isbn="12345"))
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_negative_stock_returns_400(self, api: ApiContext) -> None:
        response = await api.client.post("/books", json=payload(initial_stock=-1))
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_missing_title_returns_400(self, api: ApiContext) -> None:
        body = payload()
        del body["title"]
        response = await api.client.post("/books", json=body)
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_rejections_do_not_create_books(self, api: ApiContext) -> None:
        for bad in (payload(isbn="12345"), payload(initial_stock=-1)):
            assert (await api.client.post("/books", json=bad)).status_code == 400
        assert await api.repo.count() == 0
