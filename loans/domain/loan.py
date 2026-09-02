"""Loan domain entity for the loan service (LOAN-1)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class LoanStatus(str, Enum):
    """Lifecycle state of a loan record."""

    PENDING = "PENDING"
    ACTIVE = "ACTIVE"
    REJECTED = "REJECTED"
    RETURNED = "RETURNED"


class InvalidLoan(ValueError):
    """Raised when a loan identity field (id, user_id, isbn) is blank."""


@dataclass
class Loan:
    """A book loan record (LOAN-1).

    Invariants enforced at construction:
    - ``loan_id``, ``user_id`` and ``isbn`` are non-empty (the loan id is
      system-generated; the client never supplies it).
    - ``status`` is a :class:`LoanStatus`; a fresh loan is PENDING with no
      due date.
    - ``created_at`` is the creation moment, defaulting to "now" at
      construction (LOAN-3: the user-loan listing is ordered by it).
    """

    loan_id: str
    user_id: str
    isbn: str
    status: LoanStatus = LoanStatus.PENDING
    due_date: datetime | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self) -> None:
        """Enforce the loan identity invariants."""
        for field_name in ("loan_id", "user_id", "isbn"):
            value = getattr(self, field_name)
            if not isinstance(value, str) or not value.strip():
                raise InvalidLoan(f"{field_name} is required and must not be blank")
        if not isinstance(self.status, LoanStatus):
            self.status = LoanStatus(self.status)

    def activate(self, due_date: datetime) -> None:
        """Transition the loan to ACTIVE and set its due date."""
        self.status = LoanStatus.ACTIVE
        self.due_date = due_date

    def reject(self) -> None:
        """Transition the loan to REJECTED.

        The loan record persists but carries no due date.
        """
        self.status = LoanStatus.REJECTED
        self.due_date = None

    def return_book(self) -> None:
        """Transition an ACTIVE loan to RETURNED (LOAN-4).

        The loan keeps the due date it carried as an ACTIVE loan; the due
        date plays no part in the decision to return.
        """
        self.status = LoanStatus.RETURNED
