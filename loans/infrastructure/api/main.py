"""FastAPI application factory for the loan service."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from loans.application.create_user import DuplicateEmail, InvalidUserInput
from loans.domain.ports import UserRepository
from loans.infrastructure.api.routers.users import router as users_router

logger = logging.getLogger("loans.api")


def create_app(repository: UserRepository) -> FastAPI:
    """Build the loan service FastAPI app wired to the given repository port."""

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        """Yield; table creation is owned by the repository adapter."""
        yield

    app = FastAPI(title="Loan Service", lifespan=lifespan)
    app.state.repository = repository
    app.include_router(users_router)

    @app.exception_handler(InvalidUserInput)
    async def invalid_user_input(request: Request, exc: InvalidUserInput) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(DuplicateEmail)
    async def duplicate_email(request: Request, exc: DuplicateEmail) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    return app
