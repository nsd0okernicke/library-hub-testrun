"""Unit tests for the SQLAlchemy ProcessedLoanIdRepository adapter (CAT-4).

Runs against in-memory SQLite so the unit suite stays container-free;
the acceptance suite exercises the same adapter against real PostgreSQL.
"""

from __future__ import annotations

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine

from catalog.infrastructure.db.models import Base
from catalog.infrastructure.db.processed_loan_repository import (
    SqlAlchemyProcessedLoanIdRepository,
)


@pytest_asyncio.fixture()
async def repo() -> SqlAlchemyProcessedLoanIdRepository:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield SqlAlchemyProcessedLoanIdRepository(engine)
    await engine.dispose()


class TestSqlAlchemyProcessedLoanIdRepository:
    @pytest.mark.asyncio
    async def test_unmarked_loan_id_is_not_processed(self, repo) -> None:
        assert not await repo.has_processed("loan-r-1")

    @pytest.mark.asyncio
    async def test_mark_then_has_round_trip(self, repo) -> None:
        await repo.mark_processed("loan-r-1")
        assert await repo.has_processed("loan-r-1")

    @pytest.mark.asyncio
    async def test_other_loan_ids_unaffected(self, repo) -> None:
        await repo.mark_processed("loan-r-1")
        assert not await repo.has_processed("loan-r-2")

    @pytest.mark.asyncio
    async def test_marking_same_loan_id_twice_is_harmless(self, repo) -> None:
        await repo.mark_processed("loan-r-1")
        await repo.mark_processed("loan-r-1")
        assert await repo.has_processed("loan-r-1")
