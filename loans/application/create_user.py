"""CreateUser use case (LOAN-0): create a user with name and email."""

from __future__ import annotations

import uuid
from collections.abc import Callable

from loans.domain.ports import UserRepository
from loans.domain.user import InvalidEmail, InvalidName, User


class InvalidUserInput(ValueError):
    """Raised when the input for a new user is invalid (HTTP 400)."""


class DuplicateEmail(ValueError):
    """Raised when a user with the same email (any letter case) exists (HTTP 409)."""


class CreateUser:
    """Orchestrates creation of a new user in the loan service.

    Validates the input, rejects duplicate emails (compared
    case-insensitively), generates the user_id, and persists the new
    user through the :class:`UserRepository` port.
    """

    def __init__(
        self,
        repository: UserRepository,
        user_id_factory: Callable[[], str] | None = None,
    ) -> None:
        """Bind the use case to its repository port.

        ``user_id_factory`` may be injected for tests; by default a random
        UUID4 hex string is used.
        """
        self._repository = repository
        self._user_id_factory = user_id_factory or (lambda: uuid.uuid4().hex)

    async def __call__(self, name: str, email: str) -> User:
        """Create and persist a user.

        Raises :class:`InvalidUserInput` for an invalid name or email and
        :class:`DuplicateEmail` when the email already exists. In both
        cases nothing is persisted.
        """
        try:
            user = User(user_id=self._user_id_factory(), name=name, email=email)
        except (InvalidName, InvalidEmail) as exc:
            raise InvalidUserInput(str(exc)) from exc

        existing = await self._repository.find_by_email(email)
        if existing is not None:
            raise DuplicateEmail(f"user with email {email} already exists")

        await self._repository.save(user)
        return user
