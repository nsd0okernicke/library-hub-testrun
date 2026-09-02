"""FastAPI application factory for the loan service."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from datetime import datetime, timedelta

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from loans.application.borrow_book import InvalidBorrowInput, UnknownUser
from loans.application.create_user import DuplicateEmail, InvalidUserInput
from loans.application.get_loan import LoanNotFound
from loans.application.loan_paging import InvalidLoanQuery
from loans.application.reservation_result import ReservationResult
from loans.application.return_book import LoanNotReturnable
from loans.application.view_overdue_loans import utcnow
from loans.domain.ports import EventPublisher, LoanRepository, UserRepository
from loans.infrastructure.api.routers.loans import router as loans_router
from loans.infrastructure.api.routers.users import router as users_router

logger = logging.getLogger("loans.api")


def create_app(
    repository: UserRepository,
    loan_repository: LoanRepository | None = None,
    event_publisher: EventPublisher | None = None,
    due_date_term_days: int = 28,
    clock: Callable[[], datetime] | None = None,
) -> FastAPI:
    """Build the loan service FastAPI app wired to the given repository ports.

    When ``loan_repository`` is given, the borrow endpoint (LOAN-1) is
    mounted and the :class:`ReservationResult` event handler is exposed on
    ``app.state.reservation_result`` for the broker consumer to call, with
    the global due-date term of ``due_date_term_days`` days (default 28,
    not overridable per request). ``app.state.event_publisher`` holds the
    event publisher, if any. ``app.state.overdue_clock`` holds the clock
    the overdue listing (LOAN-5) compares due dates against; it defaults
    to the real UTC clock.
    """

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        """Yield; table creation is owned by the repository adapter."""
        yield

    app = FastAPI(title="Loan Service", lifespan=lifespan)
    app.state.repository = repository
    app.state.loans_repository = loan_repository
    app.state.event_publisher = event_publisher
    app.state.overdue_clock = clock if clock is not None else utcnow
    app.state.reservation_result = (
        ReservationResult(loan_repository, due_date_term=timedelta(days=due_date_term_days))
        if loan_repository is not None
        else None
    )
    app.include_router(users_router)
    if loan_repository is not None:
        app.include_router(loans_router)

    @app.exception_handler(InvalidUserInput)
    async def invalid_user_input(request: Request, exc: InvalidUserInput) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(DuplicateEmail)
    async def duplicate_email(request: Request, exc: DuplicateEmail) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(InvalidBorrowInput)
    async def invalid_borrow_input(request: Request, exc: InvalidBorrowInput) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(UnknownUser)
    async def unknown_user(request: Request, exc: UnknownUser) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(InvalidLoanQuery)
    async def invalid_loan_query(request: Request, exc: InvalidLoanQuery) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(LoanNotFound)
    async def loan_not_found(request: Request, exc: LoanNotFound) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(LoanNotReturnable)
    async def loan_not_returnable(request: Request, exc: LoanNotReturnable) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    return app
