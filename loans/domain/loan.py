"""Loan domain entity for the loan service (LOAN-1)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class LoanStatus(str, Enum):
    """Lifecycle state of a loan record."""

    PENDING = "PENDING"
    ACTIVE = "ACTIVE"
    REJECTED = "REJECTED"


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
    """

    loan_id: str
    user_id: str
    isbn: str
    status: LoanStatus = LoanStatus.PENDING
    due_date: datetime | None = None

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
