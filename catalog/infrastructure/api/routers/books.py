"""Books router for the catalog API (CAT-3: create, CAT-5: get by ISBN)."""

from __future__ import annotations

from typing import cast

from fastapi import APIRouter, Request, status

from catalog.application.create_book import CreateBook
from catalog.application.get_book import GetBook
from catalog.domain.book import Book
from catalog.domain.ports import BookRepository
from catalog.infrastructure.api.schemas import BookResponse, CreateBookRequest


def get_repository(request: Request) -> BookRepository:
    """FastAPI dependency: the BookRepository wired into app.state."""
    return cast(BookRepository, request.app.state.repository)


router = APIRouter()


def to_response(book: Book) -> BookResponse:
    """Map a domain book to the API response schema (normalized ISBN)."""
    return BookResponse(
        isbn=book.isbn.digits,
        title=book.title,
        author=book.author,
        genre=book.genre,
        description=book.description,
        stock=book.stock,
    )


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
    return to_response(book)


@router.get(
    "/books/{isbn}",
    response_model=BookResponse,
    summary="Retrieve a book by ISBN (CAT-5)",
)
async def get_book(
    isbn: str,
    request: Request,
) -> BookResponse:
    """Retrieve a single book by ISBN.

    Returns 200 with the book's full metadata and current stock. The
    response ISBN is always the normalized 13-digit form. An unknown or
    invalid ISBN returns 404.
    """
    repository: BookRepository = get_repository(request)
    book = await GetBook(repository)(isbn)
    return to_response(book)
