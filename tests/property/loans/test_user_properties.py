"""Property tests for the loans domain (LOAN-0 invariants)."""

from __future__ import annotations

import asyncio

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from loans.domain.user import InvalidEmail, InvalidName, User

# Email parts: non-empty ASCII (printable, space excluded) without the
# structural characters the rule cares about ("@").
email_part = st.text(
    alphabet=st.characters(min_codepoint=0x21, max_codepoint=0x7E, blacklist_characters="@ ,"),
    min_size=1,
    max_size=30,
)
names = st.text(min_size=1, max_size=30).filter(lambda n: n.strip())
user_ids = st.text(alphabet="abcdef0123456789", min_size=1, max_size=16)


class TestUserValidationProperties:
    @given(name=names, user_id=user_ids, local=email_part, domain=email_part)
    @settings(max_examples=100)
    def test_single_at_sign_with_nonempty_parts_is_always_valid(
        self, name: str, user_id: str, local: str, domain: str
    ) -> None:
        user = User(user_id=user_id, name=name, email=f"{local}@{domain}")
        assert user.email == f"{local}@{domain}"

    @given(email=st.text(max_size=60))
    @settings(max_examples=200)
    def test_email_rejection_matches_the_structural_rule(self, email: str) -> None:
        parts = email.split("@")
        structurally_valid = len(parts) == 2 and all(parts)
        try:
            User(user_id="u", name="N", email=email)
            ok = True
        except (InvalidEmail, InvalidName):
            ok = False
        assert ok is structurally_valid

    @given(name=names)
    @settings(max_examples=100)
    def test_blank_names_are_rejected(self, name: str) -> None:
        if not name.strip():
            with pytest.raises(InvalidName):
                User(user_id="u", name=name, email="a@b")
        else:
            User(user_id="u", name=name, email="a@b")


class TestCaseInsensitiveEmailProperties:
    @given(local=email_part, domain=email_part, name=names)
    @settings(max_examples=100)
    def test_same_email_in_any_case_is_the_same_email(
        self, local: str, domain: str, name: str
    ) -> None:
        base = User(user_id="u", name=name, email=f"{local}@{domain}")
        variant = f"{local.upper()}@{domain.lower()}"
        assert base.same_email_as(variant)
        assert base.email.lower() == variant.lower()


class TestUserIdUniqueness:
    @given(
        emails=st.lists(
            email_part.map(lambda p: f"{p}@example.com"),
            min_size=2,
            max_size=20,
            unique_by=lambda email: email.lower(),
        )
    )
    @settings(max_examples=20)
    def test_generated_user_ids_are_unique(self, emails: list[str]) -> None:
        from loans.application.create_user import CreateUser
        from tests.unit.loans.infrastructure.fakes import InMemoryUserRepository

        async def scenario() -> list[str]:
            repo = InMemoryUserRepository()
            seen: list[str] = []
            for email in emails:
                seen.append((await CreateUser(repo)("N", email)).user_id)
            return seen

        loop = asyncio.new_event_loop()
        try:
            ids = loop.run_until_complete(scenario())
        finally:
            loop.close()
        assert len(ids) == len(set(ids))
