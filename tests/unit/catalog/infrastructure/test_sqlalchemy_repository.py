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


class TestSqlAlchemyBookRepositorySearch:
    async def _seed(self, repo: SqlAlchemyBookRepository) -> None:
        for isbn, title, author, genre, stock in (
            ("978-3-16-148410-0", "Dune", "Frank Herbert", "Science Fiction", 7),
            ("978-3-16-148411-7", "Emma", "Jane Austen", "Novel", 1),
            ("978-3-16-148412-4", "Sapiens", "Y. N. Harari", "Non-fiction", 4),
            ("978-3-16-148413-1", "The Hobbit", "J.R.R. Tolkien", "Fantasy", 5),
        ):
            await repo.save(
                sample_book(isbn=isbn, title=title, author=author, genre=genre, stock=stock)
            )

    @pytest.mark.asyncio
    async def test_no_filters_returns_everything_ordered_by_title(self, repo) -> None:
        await self._seed(repo)
        entries, total = await repo.search(None, None, None, 1, 20)
        assert total == 4
        assert [b.title for b in entries] == ["Dune", "Emma", "Sapiens", "The Hobbit"]

    @pytest.mark.asyncio
    async def test_each_filter_matches_case_insensitive_substring(self, repo) -> None:
        await self._seed(repo)
        entries, total = await repo.search("HOBBIT", None, None, 1, 20)
        assert (total, [b.title for b in entries]) == (1, ["The Hobbit"])
        entries, total = await repo.search(None, "Tolkien", None, 1, 20)
        assert (total, [b.title for b in entries]) == (1, ["The Hobbit"])
        entries, total = await repo.search(None, None, "fiction", 1, 20)
        assert (total, [b.title for b in entries]) == (2, ["Dune", "Sapiens"])

    @pytest.mark.asyncio
    async def test_filters_combine_with_and(self, repo) -> None:
        await self._seed(repo)
        entries, total = await repo.search("Dune", "Herbert", "Science Fiction", 1, 20)
        assert (total, [b.title for b in entries]) == (1, ["Dune"])
        entries, total = await repo.search("Dune", None, "Fantasy", 1, 20)
        assert (total, entries) == (0, [])

    @pytest.mark.asyncio
    async def test_pagination_slices_the_title_ordered_matches(self, repo) -> None:
        await self._seed(repo)
        entries, total = await repo.search(None, None, None, 2, 2)
        assert total == 4
        assert [b.title for b in entries] == ["Sapiens", "The Hobbit"]

    @pytest.mark.asyncio
    async def test_page_beyond_last_match_returns_empty_list_with_full_total(self, repo) -> None:
        await self._seed(repo)
        entries, total = await repo.search(None, None, None, 3, 2)
        assert (entries, total) == ([], 4)

    @pytest.mark.asyncio
    async def test_ordering_is_case_sensitive_ascending(self, repo) -> None:
        await repo.save(sample_book(isbn="978-3-16-148410-0", title="apple"))
        await repo.save(sample_book(isbn="978-3-16-148411-7", title="Apple"))
        entries, total = await repo.search(None, None, None, 1, 20)
        assert total == 2
        assert [b.title for b in entries] == ["Apple", "apple"]

    @pytest.mark.asyncio
    async def test_search_on_empty_catalog(self, repo) -> None:
        entries, total = await repo.search("Dune", None, None, 1, 20)
        assert (entries, total) == ([], 0)
