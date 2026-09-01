"""SQLAlchemy implementation of the BookRepository port."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from catalog.domain.book import Book
from catalog.domain.isbn import Isbn13
from catalog.domain.ports import BookRepository
from catalog.infrastructure.db.models import Base, BookORM


class SqlAlchemyBookRepository(BookRepository):
    """Persists books in the catalog database through SQLAlchemy.

    ``save`` upserts by ISBN, so re-saving an existing ISBN updates it.
    """

    def __init__(self, engine: AsyncEngine) -> None:
        """Bind the repository to an async SQLAlchemy engine."""
        self._engine = engine

    async def create_all(self) -> None:
        """Create catalog tables if they do not exist yet."""
        async with self._engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def save(self, book: Book) -> None:
        """Insert or update the book row keyed by ISBN."""
        values = {
            "title": book.title,
            "author": book.author,
            "genre": book.genre,
            "description": book.description,
            "stock": book.stock,
        }
        async with AsyncSession(self._engine) as session, session.begin():
            existing = await session.get(BookORM, book.isbn.digits)
            if existing is None:
                session.add(BookORM(isbn=book.isbn.digits, **values))
            else:
                for name, value in values.items():
                    setattr(existing, name, value)

    async def find_by_isbn(self, isbn: Isbn13) -> Book | None:
        """Return the book with this ISBN, or None if it does not exist."""
        async with AsyncSession(self._engine, expire_on_commit=False) as session:
            row = await session.get(BookORM, isbn.digits)
            return None if row is None else _to_domain(row)

    async def count(self) -> int:
        """Return the total number of books in the catalog."""
        async with AsyncSession(self._engine) as session:
            result = await session.execute(select(func.count()).select_from(BookORM))
            return int(result.scalar_one())

    async def search(
        self,
        title: str | None,
        author: str | None,
        genre: str | None,
        page: int,
        page_size: int,
    ) -> tuple[list[Book], int]:
        """Return one title-ascending page of books matching all filters.

        Each non-None filter is a case-insensitive substring match
        (``ilike``); the second element is the total match count across all
        pages.
        """
        filters = [
            column.ilike(f"%{term}%")
            for column, term in (
                (BookORM.title, title),
                (BookORM.author, author),
                (BookORM.genre, genre),
            )
            if term is not None
        ]
        async with AsyncSession(self._engine, expire_on_commit=False) as session:
            total = await session.execute(select(func.count()).select_from(BookORM).where(*filters))
            rows = await session.execute(
                select(BookORM)
                .where(*filters)
                .order_by(BookORM.title)
                .limit(page_size)
                .offset((page - 1) * page_size)
            )
            entries = [_to_domain(row) for row in rows.scalars().all()]
        return entries, int(total.scalar_one())


def _to_domain(row: BookORM) -> Book:
    """Map an ORM row to the domain entity."""
    return Book(
        isbn=Isbn13(row.isbn),
        title=row.title,
        author=row.author,
        genre=row.genre,
        description=row.description,
        stock=row.stock,
    )
