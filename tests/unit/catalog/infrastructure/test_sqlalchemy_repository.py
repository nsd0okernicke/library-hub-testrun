"""Unit tests for the SQLAlchemy BookRepository adapter.

Runs against in-memory SQLite so the unit suite stays container-free;
the acceptance suite exercises the same adapter against real PostgreSQL.
"""

from __future__ import annotations

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine

from catalog.domain.book import Book
from catalog.domain.isbn import Isbn13
from catalog.infrastructure.db.book_repository import SqlAlchemyBookRepository
from catalog.infrastructure.db.models import Base


@pytest_asyncio.fixture()
async def repo() -> SqlAlchemyBookRepository:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield SqlAlchemyBookRepository(engine)
    await engine.dispose()


def sample_book(isbn: str = "9783161484100", **overrides: object) -> Book:
    base: dict[str, object] = {
        "isbn": Isbn13(isbn),
        "title": "The Hobbit",
        "author": "J.R.R. Tolkien",
        "genre": "Fantasy",
        "description": "A dwarf's tale",
        "stock": 3,
    }
    base.update(overrides)
    return Book(**base)


class TestSqlAlchemyBookRepository:
    @pytest.mark.asyncio
    async def test_save_then_find_round_trip(self, repo: SqlAlchemyBookRepository) -> None:
        book = sample_book()
        await repo.save(book)
        found = await repo.find_by_isbn(Isbn13("978-3-16-148410-0"))
        assert found == book
        assert found is not None and found.description == "A dwarf's tale"

    @pytest.mark.asyncio
    async def test_find_missing_isbn_returns_none(self, repo: SqlAlchemyBookRepository) -> None:
        assert await repo.find_by_isbn(Isbn13("9780134685991")) is None

    @pytest.mark.asyncio
    async def test_count(self, repo: SqlAlchemyBookRepository) -> None:
        assert await repo.count() == 0
        await repo.save(sample_book())
        await repo.save(sample_book(isbn="9780134685991"))
        assert await repo.count() == 2

    @pytest.mark.asyncio
    async def test_save_is_upsert_by_isbn(self, repo: SqlAlchemyBookRepository) -> None:
        await repo.save(sample_book(stock=3))
        await repo.save(sample_book(stock=7, title="The Hobbit (reissue)"))
        assert await repo.count() == 1
        found = await repo.find_by_isbn(Isbn13("9783161484100"))
        assert found is not None
        assert found.stock == 7
        assert found.title == "The Hobbit (reissue)"
