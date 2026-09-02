"""SQLAlchemy implementation of the ProcessedLoanIdRepository port (CAT-4)."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from catalog.domain.ports import ProcessedLoanIdRepository
from catalog.infrastructure.db.models import ProcessedLoanReturnORM


class SqlAlchemyProcessedLoanIdRepository(ProcessedLoanIdRepository):
    """Remembers applied loan returns in the ``processed_loan_returns`` table."""

    def __init__(self, engine: AsyncEngine) -> None:
        """Bind the repository to an async SQLAlchemy engine."""
        self._engine = engine

    async def has_processed(self, loan_id: str) -> bool:
        """Return True if a return with this loan_id was already applied."""
        async with AsyncSession(self._engine) as session:
            row = await session.get(ProcessedLoanReturnORM, loan_id)
            return row is not None

    async def mark_processed(self, loan_id: str) -> None:
        """Record that a return with this loan_id has been applied."""
        async with AsyncSession(self._engine) as session, session.begin():
            if await session.get(ProcessedLoanReturnORM, loan_id) is None:
                session.add(ProcessedLoanReturnORM(loan_id=loan_id))
