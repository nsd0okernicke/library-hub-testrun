"""Unit tests for the Isbn13 value object (CAT-3 validation rule)."""

import pytest

from catalog.domain.isbn import InvalidIsbn, Isbn13


class TestIsbn13Valid:
    def test_plain_13_digit_isbn(self) -> None:
        assert Isbn13("9783161484100").digits == "9783161484100"

    def test_hyphenated_isbn_is_accepted(self) -> None:
        assert Isbn13("978-3-16-148410-0").digits == "9783161484100"

    def test_valid_prefix_and_check_digit(self) -> None:
        # 978-0-13-468599-1 (K&R C) has a correct check digit.
        assert Isbn13("978-0-13-468599-1").digits == "9780134685991"


class TestIsbn13Invalid:
    @pytest.mark.parametrize(
        "raw",
        [
            "12345",  # too short
            "",  # empty
            "978316148410X",  # non-digit
            "978316148410A",  # non-digit
            "978-3-16-14841-0",  # 12 digits only
            "97831614841001",  # 14 digits
            "9783161484101",  # wrong check digit
            "abcdef",  # not numeric at all
        ],
    )
    def test_rejects_invalid_input(self, raw: str) -> None:
        with pytest.raises(InvalidIsbn):
            Isbn13(raw)

    def test_rejects_wrong_check_digit_with_hyphens(self) -> None:
        with pytest.raises(InvalidIsbn):
            Isbn13("978-3-16-148410-1")  # check digit is 0, not 1


class TestIsbn13Equality:
    def test_equal_regardless_of_hyphens(self) -> None:
        assert Isbn13("9783161484100") == Isbn13("978-3-16-148410-0")

    def test_hash_consistent_with_equality(self) -> None:
        assert hash(Isbn13("9783161484100")) == hash(Isbn13("978-3-16-148410-0"))
