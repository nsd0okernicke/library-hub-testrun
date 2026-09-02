"""Unit tests for the User domain entity (LOAN-0)."""

from __future__ import annotations

import pytest

from loans.domain.user import InvalidEmail, InvalidName, User


def make_user(user_id: str = "u-1", name: str = "Alice", email: str = "alice@example.com") -> User:
    return User(user_id=user_id, name=name, email=email)


class TestValidUsers:
    def test_user_holds_id_name_and_email(self) -> None:
        user = make_user()
        assert user.user_id == "u-1"
        assert user.name == "Alice"
        assert user.email == "alice@example.com"

    def test_email_is_kept_in_the_letter_case_it_was_given(self) -> None:
        user = make_user(email="Alice@Example.COM")
        assert user.email == "Alice@Example.COM"

    def test_uppercase_and_lowercase_emails_are_equal(self) -> None:
        assert make_user(email="alice@example.com").same_email_as("ALICE@Example.COM") is True

    def test_different_emails_are_not_equal(self) -> None:
        assert make_user(email="alice@example.com").same_email_as("bob@example.com") is False

    def test_name_with_surrounding_spaces_is_accepted(self) -> None:
        assert make_user(name="  Alice  ").name == "  Alice  "


class TestNameValidation:
    @pytest.mark.parametrize("name", ["", "   ", "\t", "\n"])
    def test_empty_or_blank_name_is_rejected(self, name: str) -> None:
        with pytest.raises(InvalidName):
            make_user(name=name)


class TestEmailValidation:
    @pytest.mark.parametrize(
        "email",
        [
            "",
            "not-an-email",
            "bob@",
            "@example.com",
            "bob@@example.com",
            "bob@@",
            "@",
        ],
    )
    def test_invalid_email_is_rejected(self, email: str) -> None:
        with pytest.raises(InvalidEmail):
            make_user(email=email)

    def test_single_at_sign_with_nonempty_parts_is_accepted(self) -> None:
        assert make_user(email="b@x").email == "b@x"
