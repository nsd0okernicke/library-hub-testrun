"""Shared in-memory UserRepository test double for loans unit tests.

Implements the port's documented lookup semantics (case-insensitive email
matching) so use-case and API-layer tests can run without a database.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

import httpx

from loans.domain.loan import Loan, LoanStatus
from loans.domain.ports import LoanRepository, UserRepository
from loans.domain.user import User


class InMemoryUserRepository(UserRepository):
    """In-memory UserRepository for unit tests."""

    def __init__(self) -> None:
        self._users: dict[str, User] = {}

    async def save(self, user: User) -> None:
        self._users[user.user_id] = user

    async def find_by_email(self, email: str) -> User | None:
        key = email.lower()
        for user in self._users.values():
            if user.email.lower() == key:
                return user
        return None

    async def find_by_id(self, user_id: str) -> User | None:
        return self._users.get(user_id)

    async def find_by_name(self, name: str) -> list[User]:
        return [user for user in self._users.values() if user.name == name]

    async def count(self) -> int:
        return len(self._users)


@dataclass
class LoanApiContext:
    """Holds the loans API test client and its backing fake repository."""

    client: httpx.AsyncClient
    repo: InMemoryUserRepository = field(repr=False)


class InMemoryLoanRepository(LoanRepository):
    """In-memory LoanRepository for unit tests."""

    def __init__(self) -> None:
        self._loans: dict[str, Loan] = {}

    async def save(self, loan: Loan) -> None:
        self._loans[loan.loan_id] = loan

    async def find_by_id(self, loan_id: str) -> Loan | None:
        return self._loans.get(loan_id)

    async def find_for_user(self, user_id: str, isbn: str) -> list[Loan]:
        matches = [
            loan for loan in self._loans.values() if loan.user_id == user_id and loan.isbn == isbn
        ]
        return sorted(matches, key=lambda loan: loan.loan_id)

    async def list_for_user(
        self, user_id: str, page: int, page_size: int
    ) -> tuple[list[Loan], int]:
        """Port semantics: created_at descending, loan_id ascending on ties."""
        matches = [loan for loan in self._loans.values() if loan.user_id == user_id]
        # Two stable sorts encode "created_at desc, then loan_id asc": the
        # second (primary) sort preserves the first (tiebreak) on ties.
        ordered = sorted(matches, key=lambda loan: loan.loan_id)
        ordered = sorted(ordered, key=lambda loan: loan.created_at, reverse=True)
        start = (page - 1) * page_size
        return ordered[start : start + page_size], len(matches)

    async def list_overdue(
        self, now: datetime, page: int, page_size: int
    ) -> tuple[list[Loan], int]:
        """Port semantics: ACTIVE, due_date strictly before ``now``, due_date
        ascending with ties broken by loan_id ascending."""
        matches = [
            loan
            for loan in self._loans.values()
            if loan.status == LoanStatus.ACTIVE
            and loan.due_date is not None
            and loan.due_date < now
        ]
        # Two stable sorts encode "due_date asc, then loan_id asc": the
        # second (primary) sort preserves the first (tiebreak) on ties.
        ordered = sorted(matches, key=lambda loan: loan.loan_id)
        ordered = sorted(ordered, key=lambda loan: loan.due_date)
        start = (page - 1) * page_size
        return ordered[start : start + page_size], len(matches)

    async def count(self) -> int:
        return len(self._loans)
