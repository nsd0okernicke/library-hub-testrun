"""Users router for the loan service API (LOAN-0: create user)."""

from __future__ import annotations

from typing import cast

from fastapi import APIRouter, Request, status

from loans.application.create_user import CreateUser
from loans.domain.ports import UserRepository
from loans.domain.user import User
from loans.infrastructure.api.schemas import CreateUserRequest, UserResponse


def get_repository(request: Request) -> UserRepository:
    """FastAPI dependency: the UserRepository wired into app.state."""
    return cast(UserRepository, request.app.state.repository)


router = APIRouter()


def to_response(user: User) -> UserResponse:
    """Map a domain user to the API response schema."""
    return UserResponse(user_id=user.user_id, name=user.name, email=user.email)


@router.post(
    "/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a user account with name and email (LOAN-0)",
)
async def create_user(payload: CreateUserRequest, request: Request) -> UserResponse:
    """Create a new user.

    Returns 201 with exactly user_id, name and email. An invalid name or
    email returns 400, and an already-used email (in any letter case)
    returns 409; in both cases no user is created. No authentication
    exists in the MVP.
    """
    repository: UserRepository = get_repository(request)
    user = await CreateUser(repository)(name=payload.name, email=payload.email)
    return to_response(user)
