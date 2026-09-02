"""Port interfaces for the loan service bounded context (pure domain)."""

from __future__ import annotations

from abc import ABC, abstractmethod

from loans.domain.user import User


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
