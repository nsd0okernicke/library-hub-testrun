"""Loans router for the loan service API (LOAN-1: borrow, LOAN-2: view by id,
LOAN-3: list a user's loans, LOAN-4: return, LOAN-5: overdue listing)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import cast

from fastapi import APIRouter, Request, status

from loans.application.borrow_book import BorrowBook
from loans.application.get_loan import GetLoan
from loans.application.list_user_loans import ListUserLoans
from loans.application.return_book import ReturnBook
from loans.application.view_overdue_loans import ViewOverdueLoans
from loans.domain.loan import Loan
from loans.domain.ports import EventPublisher, LoanRepository, UserRepository
from loans.infrastructure.api.schemas import (
    BorrowBookRequest,
    LoanDetailResponse,
    LoanListResponse,
    LoanResponse,
)


def get_users_repository(request: Request) -> UserRepository:
    """FastAPI dependency: the UserRepository wired into app.state."""
    return cast(UserRepository, request.app.state.repository)


def get_loan_repository(request: Request) -> LoanRepository:
    """FastAPI dependency: the LoanRepository wired into app.state."""
    return cast(LoanRepository, request.app.state.loans_repository)


def get_event_publisher(request: Request) -> EventPublisher:
    """FastAPI dependency: the EventPublisher wired into app.state."""
    return cast(EventPublisher, request.app.state.event_publisher)


def get_overdue_clock(request: Request) -> Callable[[], datetime]:
    """FastAPI dependency: the clock the overdue listing compares against."""
    return cast(Callable[[], datetime], request.app.state.overdue_clock)


def to_response(loan: Loan) -> LoanResponse:
    """Map a domain loan to the API response schema."""
    return LoanResponse(
        loan_id=loan.loan_id,
        user_id=loan.user_id,
        isbn=loan.isbn,
        status=loan.status.value,
    )


def to_detail_response(loan: Loan) -> LoanDetailResponse:
    """Map a domain loan to the five-field API response schema (LOAN-2)."""
    return LoanDetailResponse(
        loan_id=loan.loan_id,
        user_id=loan.user_id,
        isbn=loan.isbn,
        status=loan.status.value,
        due_date=loan.due_date.isoformat() if loan.due_date is not None else None,
    )


router = APIRouter()


@router.post(
    "/loans",
    response_model=LoanResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Request to borrow a book (LOAN-1)",
)
async def borrow_book(payload: BorrowBookRequest, request: Request) -> LoanResponse:
    """Accept a borrow request immediately with status 202.

    The loan starts PENDING; the reservation result arrives later as an
    event. A missing or blank user_id or isbn returns 400 and a user_id
    that does not exist in the loan service returns 404; in both cases no
    loan is created. The isbn is not validated against the catalog here.
    """
    users: UserRepository = get_users_repository(request)
    loans: LoanRepository = get_loan_repository(request)
    events: EventPublisher = get_event_publisher(request)
    loan = await BorrowBook(users, loans, events)(user_id=payload.user_id, isbn=payload.isbn)
    return to_response(loan)


@router.get(
    "/loans",
    response_model=LoanListResponse,
    summary="List all loans of one user, newest first, paginated (LOAN-3)",
)
async def list_user_loans(
    request: Request,
    user_id: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> LoanListResponse:
    """List all loans of one user (every status) with pagination.

    Returns 200 with ``total`` (all of the user's loans across pages), the
    ``page`` and ``page_size`` actually used, and the page's entries in
    created_at-descending order with ties broken by loan_id ascending; each
    entry has exactly loan_id, user_id, isbn, status and due_date. A user
    with no loans succeeds with total 0 and an empty list. A missing or
    blank user_id, or an out-of-range page/page_size, returns 400.
    """
    loans: LoanRepository = get_loan_repository(request)
    loan_page = await ListUserLoans(loans)(user_id, page=page, page_size=page_size)
    return LoanListResponse(
        total=loan_page.total,
        page=loan_page.page,
        page_size=loan_page.page_size,
        results=[to_detail_response(loan) for loan in loan_page.entries],
    )


@router.post(
    "/loans/{loan_id}/return",
    response_model=LoanDetailResponse,
    summary="Return a borrowed book (LOAN-4)",
)
async def return_book(loan_id: str, request: Request) -> LoanDetailResponse:
    """Return a borrowed book with no request body.

    Only a loan whose status is ACTIVE can be returned: it transitions to
    RETURNED, keeps the due date it carried as an ACTIVE loan, and the loan
    service publishes the BookReturned event. A PENDING, REJECTED or already
    RETURNED loan is rejected with 409 and no event; an unknown loan id is
    rejected with 404 and no event. The due date plays no part in the
    decision: past and future due dates are returned the same way.
    """
    loans: LoanRepository = get_loan_repository(request)
    events: EventPublisher = get_event_publisher(request)
    loan = await ReturnBook(loans, events)(loan_id)
    return to_detail_response(loan)


@router.get(
    "/loans/overdue",
    response_model=LoanListResponse,
    summary="List every overdue loan across all users, oldest due first (LOAN-5)",
)
async def view_overdue_loans(
    request: Request,
    page: int | None = None,
    page_size: int | None = None,
) -> LoanListResponse:
    """List every overdue loan, unfiltered by user, with pagination.

    A loan is overdue when its status is ACTIVE and its due date is
    strictly before the moment of the request; a due date equal to the
    request moment is not overdue, and PENDING, REJECTED and RETURNED
    loans are never overdue. Returns 200 with ``total`` (all overdue
    loans across pages), the ``page`` and ``page_size`` actually used, and
    the page's entries in due_date-ascending order with ties broken by
    loan_id ascending; each entry has exactly loan_id, user_id, isbn,
    status and due_date. With no overdue loans the request succeeds with
    total 0 and an empty list. An out-of-range page/page_size returns 400.

    Declared before ``/loans/{loan_id}`` so the literal path wins.
    """
    loans: LoanRepository = get_loan_repository(request)
    clock = get_overdue_clock(request)
    loan_page = await ViewOverdueLoans(loans, clock)(page=page, page_size=page_size)
    return LoanListResponse(
        total=loan_page.total,
        page=loan_page.page,
        page_size=loan_page.page_size,
        results=[to_detail_response(loan) for loan in loan_page.entries],
    )


@router.get(
    "/loans/{loan_id}",
    response_model=LoanDetailResponse,
    summary="View a single loan's current state by loan id (LOAN-2)",
)
async def get_loan(loan_id: str, request: Request) -> LoanDetailResponse:
    """View a single loan's current state by loan id.

    Returns 200 with exactly the fields loan_id, user_id, isbn, status and
    due_date; due_date is a timestamp for an ACTIVE loan and null for a
    PENDING or REJECTED loan. A loan id that does not exist in the loan
    service is rejected with 404 and no loan fields.
    """
    loans: LoanRepository = get_loan_repository(request)
    loan = await GetLoan(loans)(loan_id)
    return to_detail_response(loan)
