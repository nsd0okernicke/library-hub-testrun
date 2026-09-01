"""Property tests for the Isbn13 value object (CAT-3 invariants)."""

from __future__ import annotations

import string

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from catalog.domain.isbn import InvalidIsbn, Isbn13


def check_digit(first_12: str) -> str:
    """Compute the ISBN-13 check digit for a 12-digit prefix."""
    total = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(first_12))
    return str((10 - total % 10) % 10)


digits13 = st.text(alphabet=string.digits, min_size=13, max_size=13)
digits12 = st.text(alphabet=string.digits, min_size=12, max_size=12)


class TestIsbn13Properties:
    @given(prefix=digits12)
    @settings(max_examples=200)
    def test_prefix_with_computed_check_digit_is_valid(self, prefix: str) -> None:
        raw = prefix + check_digit(prefix)
        assert Isbn13(raw).digits == raw

    @given(prefix=digits12)
    @settings(max_examples=200)
    def test_check_digit_detection_is_total(self, prefix: str) -> None:
        """Exactly one of the ten check digits makes the ISBN valid."""
        valid = [d for d in string.digits if _no_raise(prefix + d)]
        assert valid == [check_digit(prefix)]

    @given(prefix=digits12, dash_positions=st.lists(st.integers(0, 12), max_size=4))
    @settings(max_examples=100)
    def test_hyphenation_never_changes_the_value(
        self, prefix: str, dash_positions: list[int]
    ) -> None:
        raw = prefix + check_digit(prefix)
        chars = list(raw)
        for pos in sorted(set(dash_positions)):
            chars.insert(pos, "-")
        hyphenated = "".join(chars)
        assert Isbn13(hyphenated) == Isbn13(raw)
        assert Isbn13(hyphenated).digits == raw

    @given(raw=digits13)
    @settings(max_examples=200)
    def test_wrong_check_digit_is_rejected(self, raw: str) -> None:
        if check_digit(raw[:12]) == raw[12]:
            return  # actually valid; nothing to reject
        with pytest.raises(InvalidIsbn):
            Isbn13(raw)

    @given(prefix=digits12, wrong_digit=st.integers(0, 9))
    @settings(max_examples=200)
    def test_tampered_check_digit_is_rejected(self, prefix: str, wrong_digit: int) -> None:
        correct = int(check_digit(prefix))
        if wrong_digit == correct:
            return
        tampered = prefix + str(wrong_digit)
        with pytest.raises(InvalidIsbn):
            Isbn13(tampered)

    @given(raw=st.text(min_size=0, max_size=30))
    @settings(max_examples=200)
    def test_non_numeric_input_is_rejected(self, raw: str) -> None:
        stripped = raw.replace("-", "")
        if stripped.isdigit() and len(stripped) == 13:
            return  # numeric-13 may still be valid or invalid by check digit
        with pytest.raises(InvalidIsbn):
            Isbn13(raw)


def _no_raise(raw: str) -> bool:
    try:
        Isbn13(raw)
    except InvalidIsbn:
        return False
    return True
