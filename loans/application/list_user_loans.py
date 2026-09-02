"""ListUserLoans use case (LOAN-3): paginated listing of one user's loans.

Rules encoded here (user filter and pagination validation); ordering and
paging themselves live behind the :class:`LoanRepository` port:

- ``user_id`` is required; a missing or blank value raises
  :class:`InvalidLoanQuery` (HTTP 400).
- ``page`` defaults to 1 and must be >= 1.
- ``page_size`` defaults to 20 and must satisfy 1 <= page_size <= 100.
- Any other pagination value raises :class:`InvalidLoanQuery` (HTTP 400).
- A user with no loans (existing or not) succeeds with total 0 and an
  empty entry list.
"""

from __future__ import annotations

from dataclasses import dataclass

from loans.domain.loan import Loan
from loans.domain.ports import LoanRepository

DEFAULT_PAGE = 1
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


class InvalidLoanQuery(ValueError):
    """Raised when the user filter or a pagination value is invalid (HTTP 400)."""


@dataclass(frozen=True)
class LoanPage:
    """One page of a user's loans plus the total loan count and paging used."""

    entries: tuple[Loan, ...]
    total: int
    page: int
    page_size: int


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
        page = _validate_paging("page", page, DEFAULT_PAGE, 1, None)
        page_size = _validate_paging("page_size", page_size, DEFAULT_PAGE_SIZE, 1, MAX_PAGE_SIZE)
        entries, total = await self._loans.list_for_user(user_id, page, page_size)
        return LoanPage(entries=tuple(entries), total=total, page=page, page_size=page_size)


def _validate_paging(
    name: str, value: int | None, default: int, minimum: int, maximum: int | None
) -> int:
    """Apply a paging default and enforce its inclusive range."""
    if value is None:
        return default
    if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
        raise InvalidLoanQuery(f"{name} must be an integer >= {minimum}")
    if maximum is not None and value > maximum:
        raise InvalidLoanQuery(f"{name} must be an integer <= {maximum}")
    return value
