"""Unit tests for the CreateUser use case (LOAN-0 application layer)."""

from __future__ import annotations

import pytest

from loans.application.create_user import (
    CreateUser,
    DuplicateEmail,
    InvalidUserInput,
)
from loans.domain.ports import UserRepository
from loans.domain.user import User
from tests.unit.loans.infrastructure.fakes import InMemoryUserRepository as FakeRepository


def make_use_case(repo: UserRepository, user_id_factory: object = None) -> CreateUser:
    return CreateUser(repo, user_id_factory=user_id_factory)


def existing_user(name: str = "Alice", email: str = "alice@example.com") -> User:
    return User(user_id="existing-user", name=name, email=email)


class TestCreateUserSuccess:
    @pytest.mark.asyncio
    async def test_creates_user_with_generated_id(self) -> None:
        repo = FakeRepository()
        user = await make_use_case(repo)("Bob", "bob@example.com")
        assert user.name == "Bob"
        assert user.email == "bob@example.com"
        assert user.user_id
        stored = await repo.find_by_id(user.user_id)
        assert stored is not None and stored.email == "bob@example.com"

    @pytest.mark.asyncio
    async def test_two_creations_get_different_ids(self) -> None:
        repo = FakeRepository()
        first = await make_use_case(repo)("Alice", "alice@example.com")
        second = await make_use_case(repo)("Bob", "bob@example.com")
        assert first.user_id != second.user_id

    @pytest.mark.asyncio
    async def test_injected_id_factory_is_used(self) -> None:
        repo = FakeRepository()
        user = await make_use_case(repo, user_id_factory=lambda: "fixed-id")(
            "Bob", "bob@example.com"
        )
        assert user.user_id == "fixed-id"

    @pytest.mark.asyncio
    async def test_email_keeps_the_letter_case_it_was_given(self) -> None:
        repo = FakeRepository()
        user = await make_use_case(repo)("Bob", "Bob@Example.COM")
        assert user.email == "Bob@Example.COM"


class TestCreateUserRejection:
    @pytest.mark.asyncio
    async def test_duplicate_email_in_any_case_raises_and_persists_nothing(self) -> None:
        repo = FakeRepository()
        await repo.save(existing_user())
        with pytest.raises(DuplicateEmail):
            await make_use_case(repo)("Bob", "ALICE@example.com")
        assert await repo.count() == 1

    @pytest.mark.parametrize("name", ["", "   "])
    @pytest.mark.asyncio
    async def test_invalid_name_raises(self, name: str) -> None:
        repo = FakeRepository()
        with pytest.raises(InvalidUserInput):
            await make_use_case(repo)(name, "bob@example.com")
        assert await repo.count() == 0

    @pytest.mark.parametrize("email", ["", "not-an-email", "bob@", "@example.com", "bob@@x.com"])
    @pytest.mark.asyncio
    async def test_invalid_email_raises(self, email: str) -> None:
        repo = FakeRepository()
        with pytest.raises(InvalidUserInput):
            await make_use_case(repo)("Bob", email)
        assert await repo.count() == 0
