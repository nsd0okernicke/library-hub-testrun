"""ViewOverdueLoans use case (LOAN-5): admin listing of all overdue loans.

Rules encoded here (pagination validation); the overdue decision, ordering
and paging themselves live behind the :class:`LoanRepository` port:

- A loan is overdue when its status is ACTIVE and its due_date is strictly
  before the moment of the request; due_date == now is not overdue.
- No user filter: the listing spans every user.
- ``page`` defaults to 1 and must be >= 1.
- ``page_size`` defaults to 20 and must satisfy 1 <= page_size <= 100.
- Any other pagination value raises :class:`InvalidLoanQuery` (HTTP 400).
- With no overdue loans the listing succeeds with total 0 and an empty
  entry list.

The "now" moment comes from an injectable ``clock`` so the strict
boundary comparison is deterministic under test; production wiring uses
the real UTC clock.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timezone

from loans.application.loan_paging import (
    DEFAULT_PAGE,
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    LoanPage,
    validate_paging,
)
from loans.domain.ports import LoanRepository


def utcnow() -> datetime:
    """The production clock: the current UTC moment."""
    return datetime.now(timezone.utc)


class ViewOverdueLoans:
    """List every overdue loan of every user through the LoanRepository port."""

    def __init__(
        self, loan_repository: LoanRepository, clock: Callable[[], datetime] = utcnow
    ) -> None:
        """Bind the use case to its repository port and clock."""
        self._loans = loan_repository
        self._clock = clock

    async def __call__(self, page: int | None = None, page_size: int | None = None) -> LoanPage:
        """Validate the query, list the overdue loans as of now, return the page."""
        page = validate_paging("page", page, DEFAULT_PAGE, 1, None)
        page_size = validate_paging("page_size", page_size, DEFAULT_PAGE_SIZE, 1, MAX_PAGE_SIZE)
        now = self._clock()
        entries, total = await self._loans.list_overdue(now, page, page_size)
        return LoanPage(entries=tuple(entries), total=total, page=page, page_size=page_size)
