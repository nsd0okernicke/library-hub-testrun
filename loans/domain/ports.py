"""Port interfaces for the loan service bounded context (pure domain)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime

from loans.domain.loan import Loan
from loans.domain.user import User


class LoanRepository(ABC):
    """Port for persisting and querying loan records (LOAN-1)."""

    @abstractmethod
    async def save(self, loan: Loan) -> None:
        """Persist a loan (upsert by loan_id)."""

    @abstractmethod
    async def find_by_id(self, loan_id: str) -> Loan | None:
        """Return the loan with this id, or None if it does not exist."""

    @abstractmethod
    async def find_for_user(self, user_id: str, isbn: str) -> list[Loan]:
        """Return all loans of this user for this book, sorted by loan_id
        ascending (may be empty)."""

    @abstractmethod
    async def list_for_user(
        self, user_id: str, page: int, page_size: int
    ) -> tuple[list[Loan], int]:
        """Return one page of this user's loans, ordered by created_at
        descending with ties broken by loan_id ascending; the second
        element is the user's total loan count across all pages (LOAN-3)."""

    @abstractmethod
    async def list_overdue(
        self, now: datetime, page: int, page_size: int
    ) -> tuple[list[Loan], int]:
        """Return one page of overdue loans across every user (LOAN-5).

        A loan is overdue when its status is ACTIVE and its due_date is
        strictly before ``now`` (a due date equal to ``now`` is not
        overdue). Entries are ordered by due_date ascending, ties broken
        by loan_id ascending; the second element is the total overdue
        count across all pages.
        """

    @abstractmethod
    async def count(self) -> int:
        """Return the total number of loan records."""


class EventPublisher(ABC):
    """Port for publishing loan-service domain events."""

    @abstractmethod
    async def publish_loan_request(self, loan_id: str, user_id: str, isbn: str) -> None:
        """Publish a loan request event for a newly persisted loan."""

    @abstractmethod
    async def publish_book_returned(self, loan_id: str, isbn: str) -> None:
        """Publish a BookReturned event for a loan that moved to RETURNED (LOAN-4).

        Carries the loan's isbn and loan_id — the same event the catalog
        service consumes to increase stock.
        """


class UserRepository(ABC):
    """Port for persisting and querying loan-service users."""

    @abstractmethod
    async def save(self, user: User) -> None:
        """Persist a user (upsert by user_id)."""

    @abstractmethod
    async def find_by_email(self, email: str) -> User | None:
        """Return the user with this email, or None.

        The match is case-insensitive: an email in any letter case is the
        same user.
        """

    @abstractmethod
    async def find_by_id(self, user_id: str) -> User | None:
        """Return the user with this id, or None if it does not exist."""

    @abstractmethod
    async def find_by_name(self, name: str) -> list[User]:
        """Return all users with exactly this name (may be empty)."""

    @abstractmethod
    async def count(self) -> int:
        """Return the total number of users in the loan service."""
