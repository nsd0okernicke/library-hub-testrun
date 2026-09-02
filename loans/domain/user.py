"""User domain entity for the loan service (LOAN-0)."""

from __future__ import annotations

from dataclasses import dataclass


class InvalidName(ValueError):
    """Raised when a user's name is empty or blank."""


class InvalidEmail(ValueError):
    """Raised when an email is not syntactically valid.

    A valid email contains exactly one ``@`` with a non-empty local part
    and a non-empty domain part.
    """


def is_valid_email(email: str) -> bool:
    """Return True when ``email`` has exactly one @ and nonempty parts."""
    parts = email.split("@")
    return len(parts) == 2 and all(parts)


@dataclass
class User:
    """A loan-service user account (MVP: no password, no authentication).

    Invariants enforced at construction:
    - ``user_id`` is non-empty and system-generated (the client never
      supplies it).
    - ``name`` is non-empty after stripping whitespace.
    - ``email`` is syntactically valid (exactly one ``@``, non-empty local
      and domain parts). The stored email keeps the letter case the user
      gave; uniqueness is compared case-insensitively (see
      :meth:`same_email_as`).
    """

    user_id: str
    name: str
    email: str

    def __post_init__(self) -> None:
        """Enforce the user invariants (id, non-blank name, valid email)."""
        if not isinstance(self.user_id, str) or not self.user_id.strip():
            raise InvalidName("user_id is required and must not be empty")
        if not isinstance(self.name, str) or not self.name.strip():
            raise InvalidName("name is required and must not be empty or blank")
        if not is_valid_email(self.email):
            raise InvalidEmail(f"{self.email!r} is not a valid email")

    def same_email_as(self, other_email: str) -> bool:
        """Return True when ``other_email`` matches this user's email,
        ignoring letter case."""
        return self.email.lower() == other_email.lower()
