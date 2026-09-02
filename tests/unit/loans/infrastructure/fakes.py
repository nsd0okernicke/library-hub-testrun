"""Shared in-memory UserRepository test double for loans unit tests.

Implements the port's documented lookup semantics (case-insensitive email
matching) so use-case and API-layer tests can run without a database.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import httpx

from loans.domain.ports import UserRepository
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
