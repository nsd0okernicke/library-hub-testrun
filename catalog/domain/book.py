"""Book domain entity for the catalog bounded context (CAT-3)."""

from __future__ import annotations

from dataclasses import dataclass

from catalog.domain.isbn import Isbn13


class InvalidBookField(ValueError):
    """Raised when a book field fails domain validation."""


@dataclass
class Book:
    """A book in the catalog with metadata and current stock.

    Invariants enforced at construction:
    - ``isbn`` is a valid ISBN-13 (validated by :class:`Isbn13`).
    - ``title``, ``author`` and ``genre`` are non-empty.
    - ``stock`` is an integer >= 0.
    - ``description`` is optional and defaults to the empty string.
    """

    isbn: Isbn13
    title: str
    author: str
    genre: str
    description: str = ""
    stock: int = 0

    def __post_init__(self) -> None:
        """Enforce the book invariants (non-empty required fields, stock >= 0)."""
        for name in ("title", "author", "genre"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise InvalidBookField(f"{name} is required and must not be empty")
        if not isinstance(self.stock, int) or isinstance(self.stock, bool) or self.stock < 0:
            raise InvalidBookField("stock must be an integer >= 0")
