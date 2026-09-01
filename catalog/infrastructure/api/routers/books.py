"""Books router for the catalog API (CAT-3: create book)."""

from __future__ import annotations

from typing import cast

from fastapi import APIRouter, Request, status

from catalog.application.create_book import CreateBook
from catalog.domain.ports import BookRepository
from catalog.infrastructure.api.schemas import BookResponse, CreateBookRequest


def get_repository(request: Request) -> BookRepository:
    """FastAPI dependency: the BookRepository wired into app.state."""
    return cast(BookRepository, request.app.state.repository)


router = APIRouter()


@router.post(
    "/books",
    response_model=BookResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a book with metadata and initial stock (CAT-3)",
)
async def create_book(
    payload: CreateBookRequest,
    request: Request,
) -> BookResponse:
    """Create a new book.

    Returns 201 with the created book. Invalid input returns 400 and a
    duplicate ISBN returns 409; in both cases no book is created.
    """
    repository: BookRepository = get_repository(request)
    use_case = CreateBook(repository)
    book = await use_case(
        isbn=payload.isbn,
        title=payload.title,
        author=payload.author,
        genre=payload.genre,
        initial_stock=payload.initial_stock,
        description=payload.description,
    )
    return BookResponse(
        isbn=book.isbn.digits,
        title=book.title,
        author=book.author,
        genre=book.genre,
        description=book.description,
        stock=book.stock,
    )
