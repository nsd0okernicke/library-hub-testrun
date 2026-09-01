"""ISBN-13 value object for the catalog domain.

An ISBN-13 is 13 digits with a valid check digit (weights 1 and 3).
Hyphens are accepted in the input and stripped; the normalized form is
the 13 digits without separators.
"""

from __future__ import annotations


class InvalidIsbn(ValueError):
    """Raised when a string is not a valid ISBN-13."""


class Isbn13:
    """A validated ISBN-13, stored without hyphens.

    Invalid input (non-numeric, wrong length, bad check digit) raises
    :class:`InvalidIsbn` at construction time, so a constructed value is
    always well-formed. Equality and hashing are based on the normalized
    digits, so hyphenation never matters.
    """

    __slots__ = ("_digits",)

    def __init__(self, raw: str) -> None:
        """Validate ``raw`` and store the normalized 13-digit form."""
        candidate = raw.replace("-", "")
        if not candidate.isdigit():
            raise InvalidIsbn(f"not numeric: {raw!r}")
        if len(candidate) != 13:
            raise InvalidIsbn(f"expected 13 digits, got {len(candidate)}: {raw!r}")
        if not self._check_digit_ok(candidate):
            raise InvalidIsbn(f"bad check digit: {raw!r}")
        self._digits: str = candidate

    @staticmethod
    def _check_digit_ok(candidate: str) -> bool:
        """Return True if the 13th digit is the ISBN-13 check digit."""
        total = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(candidate))
        return total % 10 == 0

    @property
    def digits(self) -> str:
        """The normalized 13-digit form without hyphens."""
        return self._digits

    def __eq__(self, other: object) -> bool:
        """Two ISBNs are equal iff their normalized digits are equal."""
        return isinstance(other, Isbn13) and self._digits == other._digits

    def __hash__(self) -> int:
        """Hash consistent with :meth:`__eq__`."""
        return hash(self._digits)

    def __str__(self) -> str:
        """The normalized digit string."""
        return self._digits
