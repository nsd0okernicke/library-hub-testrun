"""SQLAlchemy implementation of the UserRepository port."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from loans.domain.ports import UserRepository
from loans.domain.user import User
from loans.infrastructure.db.models import Base, UserORM


class SqlAlchemyUserRepository(UserRepository):
    """Persists loan-service users through SQLAlchemy.

    Email lookups are case-insensitive via the ``email_key`` column.
    """

    def __init__(self, engine: AsyncEngine) -> None:
        """Bind the repository to an async SQLAlchemy engine."""
        self._engine = engine

    async def create_all(self) -> None:
        """Create loan service tables if they do not exist yet."""
        async with self._engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def save(self, user: User) -> None:
        """Insert or update the user row keyed by user_id."""
        values = {
            "name": user.name,
            "email": user.email,
            "email_key": user.email.lower(),
        }
        async with AsyncSession(self._engine) as session, session.begin():
            existing = await session.get(UserORM, user.user_id)
            if existing is None:
                session.add(UserORM(user_id=user.user_id, **values))
            else:
                for name, value in values.items():
                    setattr(existing, name, value)

    async def find_by_email(self, email: str) -> User | None:
        """Return the user with this email (any letter case), or None."""
        async with AsyncSession(self._engine, expire_on_commit=False) as session:
            result = await session.execute(
                select(UserORM).where(UserORM.email_key == email.lower())
            )
            row = result.scalar_one_or_none()
            return None if row is None else _to_domain(row)

    async def find_by_id(self, user_id: str) -> User | None:
        """Return the user with this id, or None if it does not exist."""
        async with AsyncSession(self._engine, expire_on_commit=False) as session:
            row = await session.get(UserORM, user_id)
            return None if row is None else _to_domain(row)

    async def find_by_name(self, name: str) -> list[User]:
        """Return all users with exactly this name (may be empty)."""
        async with AsyncSession(self._engine, expire_on_commit=False) as session:
            result = await session.execute(select(UserORM).where(UserORM.name == name))
            return [_to_domain(row) for row in result.scalars().all()]

    async def count(self) -> int:
        """Return the total number of users in the loan service."""
        async with AsyncSession(self._engine) as session:
            result = await session.execute(select(func.count()).select_from(UserORM))
            return int(result.scalar_one())


def _to_domain(row: UserORM) -> User:
    """Map an ORM row to the domain entity."""
    return User(user_id=row.user_id, name=row.name, email=row.email)
