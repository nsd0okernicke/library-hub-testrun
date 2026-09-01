"""CreateBook use case (CAT-3): create a book with metadata and initial stock."""

from __future__ import annotations

from catalog.domain.book import Book, InvalidBookField
from catalog.domain.isbn import InvalidIsbn, Isbn13
from catalog.domain.ports import BookRepository


class InvalidBookInput(ValueError):
    """Raised when the input for a new book is invalid (HTTP 400)."""


class DuplicateIsbn(ValueError):
    """Raised when a book with the same ISBN already exists (HTTP 409)."""


class CreateBook:
    """Orchestrates creation of a new book in the catalog.

    Validates the input, rejects duplicate ISBNs, and persists the new
    book through the :class:`BookRepository` port.
    """

    def __init__(self, repository: BookRepository) -> None:
        """Bind the use case to its repository port."""
        self._repository = repository

    async def __call__(
        self,
        isbn: str,
        title: str,
        author: str,
        genre: str,
        initial_stock: int,
        description: str = "",
    ) -> Book:
        """Create and persist a book.

        Raises :class:`InvalidBookInput` for invalid input and
        :class:`DuplicateIsbn` when the ISBN already exists. In both
        cases nothing is persisted.
        """
        try:
            book = Book(
                isbn=Isbn13(isbn),
                title=title,
                author=author,
                genre=genre,
                description=description,
                stock=initial_stock,
            )
        except (InvalidIsbn, InvalidBookField) as exc:
            raise InvalidBookInput(str(exc)) from exc

        existing = await self._repository.find_by_isbn(book.isbn)
        if existing is not None:
            raise DuplicateIsbn(f"isbn {book.isbn.digits} already exists")

        await self._repository.save(book)
        return book
