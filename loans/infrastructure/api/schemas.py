"""Pydantic request/response schemas for the loan service API (LOAN-0).

Validation is intentionally minimal here: the domain layer is the single
source of truth for input rules, and the API maps domain rejections to
HTTP 400. Fields therefore default to empty values rather than failing
at the schema level (which would surface as 422).
"""

from __future__ import annotations

from pydantic import BaseModel


class CreateUserRequest(BaseModel):
    """Request body for POST /users."""

    name: str = ""
    email: str = ""


class UserResponse(BaseModel):
    """A user as returned by the loan service API.

    Exactly three fields: the generated user_id, the name, and the email.
    """

    user_id: str
    name: str
    email: str
