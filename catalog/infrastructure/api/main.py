"""FastAPI application factory for the catalog service."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import create_async_engine

from catalog.application.add_stock import InvalidStockInput
from catalog.application.book_returned import BookReturned
from catalog.application.create_book import DuplicateIsbn, InvalidBookInput
from catalog.application.get_book import BookNotFound
from catalog.application.search_books import InvalidSearchQuery
from catalog.domain.ports import BookRepository, ProcessedLoanIdRepository
from catalog.infrastructure.api.routers.books import router as books_router
from catalog.infrastructure.config.settings import CatalogSettings
from catalog.infrastructure.db.book_repository import SqlAlchemyBookRepository
from catalog.infrastructure.db.processed_loan_repository import (
    SqlAlchemyProcessedLoanIdRepository,
)

logger = logging.getLogger("catalog.api")


def create_app(
    repository: BookRepository, loan_returns: ProcessedLoanIdRepository | None = None
) -> FastAPI:
    """Build the catalog FastAPI app wired to the given repository ports.

    When ``loan_returns`` is given, the :class:`BookReturned` event handler
    is exposed on ``app.state.book_returned`` for the broker consumer to
    call; otherwise ``app.state.book_returned`` is ``None``.
    """

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        """Ensure catalog tables exist when the service starts."""
        if isinstance(repository, SqlAlchemyBookRepository):
            await repository.create_all()
        yield

    app = FastAPI(title="Catalog Service", lifespan=lifespan)
    app.state.repository = repository
    app.state.book_returned = (
        BookReturned(repository, loan_returns) if loan_returns is not None else None
    )
    app.include_router(books_router)

    @app.exception_handler(InvalidBookInput)
    async def invalid_book_input(request: Request, exc: InvalidBookInput) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(DuplicateIsbn)
    async def duplicate_isbn(request: Request, exc: DuplicateIsbn) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(BookNotFound)
    async def book_not_found(request: Request, exc: BookNotFound) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(InvalidSearchQuery)
    async def invalid_search_query(request: Request, exc: InvalidSearchQuery) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(InvalidStockInput)
    async def invalid_stock_input(request: Request, exc: InvalidStockInput) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    return app


def build_production_app() -> FastAPI:
    """Wire the production catalog app (real database from settings)."""
    settings = CatalogSettings()
    engine = create_async_engine(settings.database_url)
    repository = SqlAlchemyBookRepository(engine)
    loan_returns = SqlAlchemyProcessedLoanIdRepository(engine)
    app = create_app(repository, loan_returns)
    app.state.engine = engine

    @app.on_event("shutdown")
    async def dispose_engine() -> None:
        await engine.dispose()

    logger.info("catalog service wired to %s", settings.database_url.split("@")[-1])
    return app


app = build_production_app()
