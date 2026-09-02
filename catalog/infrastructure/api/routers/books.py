"""Books router for the catalog API (CAT-3: create, CAT-2: availability,
CAT-1: search, CAT-5: get by ISBN)."""

from __future__ import annotations

from typing import cast

from fastapi import APIRouter, Request, status

from catalog.application.add_stock import AddStock
from catalog.application.check_book_availability import CheckBookAvailability
from catalog.application.create_book import CreateBook
from catalog.application.get_book import GetBook
from catalog.application.search_books import SearchBooks
from catalog.domain.book import Book
from catalog.domain.ports import BookRepository
from catalog.infrastructure.api.schemas import (
    AddStockCountRequest,
    AvailabilityResponse,
    BookResponse,
    CreateBookRequest,
    SearchResponse,
)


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
    "/books",
    response_model=SearchResponse,
    summary="Search books with optional title/author/genre filters and pagination (CAT-1)",
)
async def search_books(
    request: Request,
    title: str | None = None,
    author: str | None = None,
    genre: str | None = None,
    page: int | None = None,
    page_size: int | None = None,
) -> SearchResponse:
    """Search the catalog with case-insensitive substring filters (AND).

    Returns 200 with ``total`` (all matches across pages), the ``page`` and
    ``page_size`` actually used, and ``results`` (full metadata plus current
    stock, title-ascending) for that page. A page beyond the last match
    returns an empty list. Out-of-range pagination values return 400.
    """
    repository: BookRepository = get_repository(request)
    search_page = await SearchBooks(repository)(
        title=title, author=author, genre=genre, page=page, page_size=page_size
    )
    return SearchResponse(
        total=search_page.total,
        page=search_page.page,
        page_size=search_page.page_size,
        results=[to_response(book) for book in search_page.entries],
    )


@router.get(
    "/books/{isbn}/availability",
    response_model=AvailabilityResponse,
    summary="Check a book's current available stock by ISBN (CAT-2)",
)
async def check_book_availability(
    isbn: str,
    request: Request,
) -> AvailabilityResponse:
    """Check whether a book is currently available by ISBN.

    Returns 200 with exactly two fields: the normalized 13-digit ISBN and
    the current available stock count. A zero count is a successful check,
    not an error. An unknown or invalid ISBN returns 404.
    """
    repository: BookRepository = get_repository(request)
    availability = await CheckBookAvailability(repository)(isbn)
    return AvailabilityResponse(
        isbn=availability.isbn.digits, available_count=availability.available_count
    )


@router.post(
    "/books/{isbn}/stock",
    response_model=AvailabilityResponse,
    summary="Add copies to a book's stock (CAT-6)",
)
async def add_stock(
    isbn: str,
    payload: AddStockCountRequest,
    request: Request,
) -> AvailabilityResponse:
    """Add copies to a book's stock (internal operations surface).

    Returns 200 with exactly two fields: the normalized 13-digit ISBN
    and the book's new stock count. An invalid count (not an integer >=
    1) or an invalid ISBN-13 returns 400; a valid ISBN with no catalog
    book returns 404 and no book is created. Every rejected request
    changes no stock.
    """
    repository: BookRepository = get_repository(request)
    result = await AddStock(repository)(isbn, payload.count)
    return AvailabilityResponse(isbn=result.isbn.digits, available_count=result.available_count)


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
