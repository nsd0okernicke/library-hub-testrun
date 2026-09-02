"""Unit tests for the SQLAlchemy UserRepository adapter (LOAN-0).

Runs against in-memory SQLite so the unit suite stays container-free;
the acceptance suite exercises the same adapter against real PostgreSQL.
"""

from __future__ import annotations

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine

from loans.domain.user import User
from loans.infrastructure.db.models import Base
from loans.infrastructure.db.user_repository import SqlAlchemyUserRepository


@pytest_asyncio.fixture()
async def repo() -> SqlAlchemyUserRepository:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield SqlAlchemyUserRepository(engine)
    await engine.dispose()


def alice(name: str = "Alice", email: str = "alice@example.com") -> User:
    return User(user_id="u-1", name=name, email=email)


class TestSqlAlchemyUserRepository:
    @pytest.mark.asyncio
    async def test_save_then_find_by_id(self, repo: SqlAlchemyUserRepository) -> None:
        await repo.save(alice())
        found = await repo.find_by_id("u-1")
        assert found is not None and found.email == "alice@example.com"

    @pytest.mark.asyncio
    async def test_find_by_email_is_case_insensitive(self, repo: SqlAlchemyUserRepository) -> None:
        await repo.save(alice())
        assert (await repo.find_by_email("ALICE@Example.COM")) is not None
        assert (await repo.find_by_email("Alice@example.com")) is not None

    @pytest.mark.asyncio
    async def test_unknown_email_and_id_return_none(self, repo: SqlAlchemyUserRepository) -> None:
        assert await repo.find_by_email("nobody@example.com") is None
        assert await repo.find_by_id("missing") is None

    @pytest.mark.asyncio
    async def test_find_by_name_returns_matching_users(
        self, repo: SqlAlchemyUserRepository
    ) -> None:
        await repo.save(alice())
        await repo.save(User(user_id="u-2", name="Alice", email="alice2@example.com"))
        await repo.save(User(user_id="u-3", name="Bob", email="bob@example.com"))
        assert [u.user_id for u in await repo.find_by_name("Alice")] == ["u-1", "u-2"]
        assert await repo.find_by_name("Nobody") == []

    @pytest.mark.asyncio
    async def test_count(self, repo: SqlAlchemyUserRepository) -> None:
        assert await repo.count() == 0
        await repo.save(alice())
        assert await repo.count() == 1

    @pytest.mark.asyncio
    async def test_upsert_updates_the_same_user(self, repo: SqlAlchemyUserRepository) -> None:
        await repo.save(alice())
        await repo.save(User(user_id="u-1", name="Alice B", email="alice@example.com"))
        assert await repo.count() == 1
        assert (await repo.find_by_id("u-1")).name == "Alice B"

    @pytest.mark.asyncio
    async def test_email_case_is_preserved_on_save(self, repo: SqlAlchemyUserRepository) -> None:
        await repo.save(alice(email="Alice@Example.COM"))
        assert (await repo.find_by_id("u-1")).email == "Alice@Example.COM"
