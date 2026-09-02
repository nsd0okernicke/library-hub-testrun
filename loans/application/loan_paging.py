"""Shared loan-listing pagination rules (LOAN-3, reused by LOAN-5).

- ``page`` defaults to 1 and must be >= 1.
- ``page_size`` defaults to 20 and must satisfy 1 <= page_size <= 100.
- Any other value raises :class:`InvalidLoanQuery` (HTTP 400).
"""

from __future__ import annotations

from dataclasses import dataclass

from loans.domain.loan import Loan

DEFAULT_PAGE = 1
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


class InvalidLoanQuery(ValueError):
    """Raised when a loan-listing query or pagination value is invalid (HTTP 400)."""


@dataclass(frozen=True)
class LoanPage:
    """One page of loans plus the total count across all pages and paging used."""

    entries: tuple[Loan, ...]
    total: int
    page: int
    page_size: int


def validate_paging(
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
