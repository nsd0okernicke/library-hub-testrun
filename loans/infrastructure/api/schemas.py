"""Pydantic request/response schemas for the loan service API (LOAN-0).

Validation is intentionally minimal here: the domain layer is the single
source of truth for input rules, and the API maps domain rejections to
HTTP 400. Fields therefore default to empty values rather than failing
at the schema level (which would surface as 422).
"""

from __future__ import annotations

from pydantic import BaseModel


class CreateUserRequest(BaseModel):
    """Request body for POST /users."""

    name: str = ""
    email: str = ""


class BorrowBookRequest(BaseModel):
    """Request body for POST /loans (LOAN-1).

    Both fields default to empty values so a missing field surfaces as a
    400 from the use case instead of a 422 from schema validation.
    """

    user_id: str = ""
    isbn: str = ""


class UserResponse(BaseModel):
    """A user as returned by the loan service API.

    Exactly three fields: the generated user_id, the name, and the email.
    """

    user_id: str
    name: str
    email: str


class LoanResponse(BaseModel):
    """A loan as returned by the loan service API (LOAN-1).

    Exactly four fields: the generated loan_id, the user_id, the isbn and
    the loan status.
    """

    loan_id: str
    user_id: str
    isbn: str
    status: str


class LoanDetailResponse(BaseModel):
    """A loan as returned by GET /loans/{loan_id} (LOAN-2).

    Exactly five fields: the loan_id, the user_id, the isbn, the current
    status and the due date (an ISO-8601 timestamp for an ACTIVE loan,
    null for a PENDING or REJECTED loan).
    """

    loan_id: str
    user_id: str
    isbn: str
    status: str
    due_date: str | None


class LoanListResponse(BaseModel):
    """Response for GET /loans?user_id (LOAN-3): one page plus the total count.

    ``total`` is the user's loan count across all pages; ``results`` are the
    page's entries in created_at-descending order, each with exactly the
    five fields of :class:`LoanDetailResponse`.
    """

    total: int
    page: int
    page_size: int
    results: list[LoanDetailResponse]
