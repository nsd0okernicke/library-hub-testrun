"""SQLAlchemy implementation of the LoanRepository port (LOAN-1)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from loans.domain.loan import Loan, LoanStatus
from loans.domain.ports import LoanRepository
from loans.infrastructure.db.models import Base, LoanORM


class SqlAlchemyLoanRepository(LoanRepository):
    """Persists loan records through SQLAlchemy."""

    def __init__(self, engine: AsyncEngine) -> None:
        """Bind the repository to an async SQLAlchemy engine."""
        self._engine = engine

    async def create_all(self) -> None:
        """Create loan service tables if they do not exist yet."""
        async with self._engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def save(self, loan: Loan) -> None:
        """Insert or update the loan row keyed by loan_id.

        ``created_at`` is only written on insert; re-saving (upsert) keeps
        the original creation moment.
        """
        values = {
            "user_id": loan.user_id,
            "isbn": loan.isbn,
            "status": loan.status.value,
            "due_date": loan.due_date,
        }
        async with AsyncSession(self._engine) as session, session.begin():
            existing = await session.get(LoanORM, loan.loan_id)
            if existing is None:
                session.add(LoanORM(loan_id=loan.loan_id, created_at=loan.created_at, **values))
            else:
                for name, value in values.items():
                    setattr(existing, name, value)

    async def find_by_id(self, loan_id: str) -> Loan | None:
        """Return the loan with this id, or None if it does not exist."""
        async with AsyncSession(self._engine, expire_on_commit=False) as session:
            row = await session.get(LoanORM, loan_id)
            return None if row is None else _to_domain(row)

    async def find_for_user(self, user_id: str, isbn: str) -> list[Loan]:
        """Return all loans of this user for this book, sorted by loan_id
        ascending (may be empty)."""
        async with AsyncSession(self._engine, expire_on_commit=False) as session:
            result = await session.execute(
                select(LoanORM)
                .where(LoanORM.user_id == user_id, LoanORM.isbn == isbn)
                .order_by(LoanORM.loan_id)
            )
            return [_to_domain(row) for row in result.scalars().all()]

    async def list_for_user(
        self, user_id: str, page: int, page_size: int
    ) -> tuple[list[Loan], int]:
        """Return one page of this user's loans, ordered by created_at
        descending with ties broken by loan_id ascending; the second
        element is the user's total loan count across all pages (LOAN-3)."""
        async with AsyncSession(self._engine, expire_on_commit=False) as session:
            where = LoanORM.user_id == user_id
            total = await session.execute(select(func.count()).select_from(LoanORM).where(where))
            rows = await session.execute(
                select(LoanORM)
                .where(where)
                .order_by(LoanORM.created_at.desc(), LoanORM.loan_id)
                .limit(page_size)
                .offset((page - 1) * page_size)
            )
            return [_to_domain(row) for row in rows.scalars().all()], int(total.scalar_one())

    async def list_overdue(
        self, now: datetime, page: int, page_size: int
    ) -> tuple[list[Loan], int]:
        """Return one page of overdue loans across every user (LOAN-5):
        ACTIVE loans with a due date strictly before ``now``, ordered by
        due_date ascending with ties broken by loan_id ascending; the
        second element is the total overdue count across all pages."""
        async with AsyncSession(self._engine, expire_on_commit=False) as session:
            where = and_(
                LoanORM.status == LoanStatus.ACTIVE.value,
                LoanORM.due_date.is_not(None),
                LoanORM.due_date < now,
            )
            total = await session.execute(select(func.count()).select_from(LoanORM).where(where))
            rows = await session.execute(
                select(LoanORM)
                .where(where)
                .order_by(LoanORM.due_date, LoanORM.loan_id)
                .limit(page_size)
                .offset((page - 1) * page_size)
            )
            return [_to_domain(row) for row in rows.scalars().all()], int(total.scalar_one())

    async def count(self) -> int:
        """Return the total number of loan records."""
        async with AsyncSession(self._engine) as session:
            result = await session.execute(select(func.count()).select_from(LoanORM))
            return int(result.scalar_one())


def _to_domain(row: LoanORM) -> Loan:
    """Map an ORM row to the domain entity."""
    return Loan(
        loan_id=row.loan_id,
        user_id=row.user_id,
        isbn=row.isbn,
        status=LoanStatus(row.status),
        due_date=row.due_date,
        created_at=row.created_at,
    )
