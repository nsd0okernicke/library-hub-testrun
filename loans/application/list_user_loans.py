"""ListUserLoans use case (LOAN-3): paginated listing of one user's loans.

Rules encoded here (user filter); ordering and paging live behind the
:class:`LoanRepository` port and the shared pagination rules in
:mod:`loans.application.loan_paging`:

- ``user_id`` is required; a missing or blank value raises
  :class:`InvalidLoanQuery` (HTTP 400).
- A user with no loans (existing or not) succeeds with total 0 and an
  empty entry list.
"""

from __future__ import annotations

from loans.application.loan_paging import (
    DEFAULT_PAGE,
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    InvalidLoanQuery,
    LoanPage,
    validate_paging,
)
from loans.domain.ports import LoanRepository


class ListUserLoans:
    """List one user's loans of every status through the LoanRepository port."""

    def __init__(self, loan_repository: LoanRepository) -> None:
        """Bind the use case to its repository port."""
        self._loans = loan_repository

    async def __call__(
        self,
        user_id: str | None,
        page: int | None = None,
        page_size: int | None = None,
    ) -> LoanPage:
        """Validate the query, list the user's loans, and return the page."""
        if user_id is None or not user_id.strip():
            raise InvalidLoanQuery("user_id is required and must not be blank")
        page = validate_paging("page", page, DEFAULT_PAGE, 1, None)
        page_size = validate_paging("page_size", page_size, DEFAULT_PAGE_SIZE, 1, MAX_PAGE_SIZE)
        entries, total = await self._loans.list_for_user(user_id, page, page_size)
        return LoanPage(entries=tuple(entries), total=total, page=page, page_size=page_size)
