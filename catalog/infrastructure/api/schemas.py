"""Pydantic request/response schemas for the catalog API (CAT-3).

Validation is intentionally minimal here: the domain layer is the single
source of truth for input rules, and the API maps domain rejections to
HTTP 400. Fields therefore default to empty values rather than failing
at the schema level (which would surface as 422).
"""

from __future__ import annotations

from pydantic import BaseModel


class CreateBookRequest(BaseModel):
    """Request body for POST /books."""

    isbn: str = ""
    title: str = ""
    author: str = ""
    genre: str = ""
    description: str = ""
    initial_stock: int = 0


class BookResponse(BaseModel):
    """A book as returned by the catalog API."""

    isbn: str
    title: str
    author: str
    genre: str
    description: str
    stock: int


class AvailabilityResponse(BaseModel):
    """Response for GET /books/{isbn}/availability (CAT-2).

    Exactly two fields: the normalized ISBN and the current available
    stock count. No other book metadata.
    """

    isbn: str
    available_count: int


class AddStockCountRequest(BaseModel):
    """Request body for POST /books/{isbn}/stock (CAT-6).

    ``count`` is declared as free-form so a missing or non-integer value
    reaches the domain, which reports it as HTTP 400 rather than letting
    the schema surface 422.
    """

    count: object | None = None


class SearchResponse(BaseModel):
    """Response for GET /books: one page of matches plus the total count."""

    total: int
    page: int
    page_size: int
    results: list[BookResponse]
