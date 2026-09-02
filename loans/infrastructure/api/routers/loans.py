"""Loans router for the loan service API (LOAN-1: borrow, LOAN-2: view by id)."""

from __future__ import annotations

from typing import cast

from fastapi import APIRouter, Request, status

from loans.application.borrow_book import BorrowBook
from loans.application.get_loan import GetLoan
from loans.domain.loan import Loan
from loans.domain.ports import EventPublisher, LoanRepository, UserRepository
from loans.infrastructure.api.schemas import (
    BorrowBookRequest,
    LoanDetailResponse,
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
