"""Acceptance test fixtures for the catalog service.

Uses Testcontainers to start a real PostgreSQL, wires the production
FastAPI app to it, and exposes an httpx ASGI client for the steps.
The books table is truncated between scenarios for isolation.

pytest-bdd has no async support: step definitions run synchronously.
The whole async stack (SQLAlchemy engine, httpx client, app) is therefore
driven on a single function-scoped event loop (``loop``) that both the
fixtures and the step definitions share, and is torn down before the loop
closes.
"""

from __future__ import annotations

import asyncio
import logging
import shutil
import subprocess
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from testcontainers.postgres import PostgresContainer

from catalog.infrastructure.api.main import create_app
from catalog.infrastructure.db.book_repository import SqlAlchemyBookRepository
from catalog.infrastructure.db.processed_loan_repository import (
    SqlAlchemyProcessedLoanIdRepository,
)
from loans.infrastructure.api.main import create_app as create_loan_app
from loans.infrastructure.db.loan_repository import SqlAlchemyLoanRepository
from loans.infrastructure.db.user_repository import SqlAlchemyUserRepository
from loans.infrastructure.events import InMemoryEventPublisher

logger = logging.getLogger("catalog.acceptance")


def _docker_available() -> bool:
    """Probe for a reachable container engine before the suite runs."""
    if shutil.which("docker") is None:
        return False
    probe = subprocess.run(
        ["docker", "info"],
        capture_output=True,
        timeout=20,
    )
    return probe.returncode == 0


@pytest.fixture(scope="session")
def docker_ok() -> bool:
    return _docker_available()


@pytest.fixture(scope="session")
def postgres_container(docker_ok: bool) -> Iterator[PostgresContainer]:
    """Start one shared PostgreSQL container for the whole acceptance session."""
    if not docker_ok:
        pytest.skip("container engine unavailable; acceptance suite skipped")
    container = PostgresContainer("postgres:16-alpine")
    with container:
        yield container


@pytest.fixture()
def loop() -> Iterator[asyncio.AbstractEventLoop]:
    """One event loop per test, shared by fixtures and (sync) BDD steps."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


def _asyncpg_url(container: PostgresContainer) -> str:
    """Build an asyncpg connection URL for the Testcontainers Postgres."""
    host = container.get_container_host_ip()
    port = container.get_exposed_port(5432)
    return (
        f"postgresql+asyncpg://{container.username}:{container.password}"
        f"@{host}:{port}/{container.dbname}"
    )


@pytest.fixture()
def catalog_engine(loop: asyncio.AbstractEventLoop, postgres_container: PostgresContainer):
    """Yield an async engine bound to the shared catalog Postgres."""
    engine = create_async_engine(_asyncpg_url(postgres_container))
    yield engine
    loop.run_until_complete(engine.dispose())


@pytest.fixture()
def repository(loop: asyncio.AbstractEventLoop, catalog_engine) -> SqlAlchemyBookRepository:
    repo = SqlAlchemyBookRepository(catalog_engine)
    loop.run_until_complete(repo.create_all())
    return repo


@pytest.fixture()
def loan_returns(
    loop: asyncio.AbstractEventLoop, catalog_engine, repository
) -> SqlAlchemyProcessedLoanIdRepository:
    """Processed-loan-return port on the shared catalog Postgres."""
    return SqlAlchemyProcessedLoanIdRepository(catalog_engine)


@pytest.fixture(autouse=True)
def _truncate_books(
    loop: asyncio.AbstractEventLoop,
    repository: SqlAlchemyBookRepository,
    loan_returns: SqlAlchemyProcessedLoanIdRepository,
    catalog_engine: Any,
) -> Iterator[None]:
    """Reset the catalog before and after each scenario."""

    async def _truncate() -> None:
        async with catalog_engine.begin() as conn:
            await conn.execute(
                text("TRUNCATE books, processed_loan_returns RESTART IDENTITY CASCADE")
            )

    loop.run_until_complete(_truncate())
    yield
    loop.run_until_complete(_truncate())


@pytest.fixture()
def app(repository: SqlAlchemyBookRepository, loan_returns) -> FastAPI:
    """The production catalog app wired to the container DB ports."""
    return create_app(repository, loan_returns)


@pytest.fixture()
def client(loop: asyncio.AbstractEventLoop, app) -> Iterator[httpx.AsyncClient]:
    """ASGI client bound to the production app wired to the container DB."""
    transport = httpx.ASGITransport(app=app)
    c = httpx.AsyncClient(transport=transport, base_url="http://catalog.test")
    yield c
    loop.run_until_complete(c.aclose())


@pytest.fixture()
def loans_repository(loop: asyncio.AbstractEventLoop, catalog_engine) -> SqlAlchemyUserRepository:
    """Loan service user port on the shared Postgres (own ``users`` table)."""
    repo = SqlAlchemyUserRepository(catalog_engine)
    loop.run_until_complete(repo.create_all())
    return repo


@pytest.fixture()
def loans_loan_repository(
    loop: asyncio.AbstractEventLoop, catalog_engine
) -> SqlAlchemyLoanRepository:
    """Loan service loan-record port on the shared Postgres (``loans`` table)."""
    repo = SqlAlchemyLoanRepository(catalog_engine)
    loop.run_until_complete(repo.create_all())
    return repo


@pytest.fixture()
def loan_events() -> InMemoryEventPublisher:
    """In-memory event log wired into the loan service app."""
    return InMemoryEventPublisher()


@pytest.fixture(autouse=True)
def _truncate_users(
    loop: asyncio.AbstractEventLoop,
    loans_repository: SqlAlchemyUserRepository,
    loans_loan_repository: SqlAlchemyLoanRepository,
    catalog_engine: Any,
) -> Iterator[None]:
    """Reset the loan service tables before and after each scenario."""

    async def _truncate() -> None:
        async with catalog_engine.begin() as conn:
            await conn.execute(text("TRUNCATE users, loans RESTART IDENTITY CASCADE"))

    loop.run_until_complete(_truncate())
    yield
    loop.run_until_complete(_truncate())


@pytest.fixture()
def loans_app(
    loans_repository: SqlAlchemyUserRepository,
    loans_loan_repository: SqlAlchemyLoanRepository,
    loan_events: InMemoryEventPublisher,
) -> FastAPI:
    """The production loan service app wired to the container DB ports."""
    return create_loan_app(loans_repository, loans_loan_repository, loan_events)


@pytest.fixture()
def loans_client(
    loop: asyncio.AbstractEventLoop, loans_app: FastAPI
) -> Iterator[httpx.AsyncClient]:
    """ASGI client bound to the production loan service app."""
    transport = httpx.ASGITransport(app=loans_app)
    c = httpx.AsyncClient(transport=transport, base_url="http://loans.test")
    yield c
    loop.run_until_complete(c.aclose())


@pytest.fixture()
def context() -> dict[str, object]:
    """Mutable per-scenario state shared between step definitions."""
    return {}
