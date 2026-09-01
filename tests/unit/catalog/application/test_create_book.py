"""Unit tests for the CreateBook use case (CAT-3 application layer)."""

from __future__ import annotations

import pytest

from catalog.application.create_book import (
    CreateBook,
    DuplicateIsbn,
    InvalidBookInput,
)
from catalog.domain.book import Book
from catalog.domain.isbn import Isbn13
from catalog.domain.ports import BookRepository


class FakeRepository(BookRepository):
    """In-memory BookRepository for unit tests."""

    def __init__(self) -> None:
        self._books: dict[str, Book] = {}

    async def save(self, book: Book) -> None:
        self._books[book.isbn.digits] = book

    async def find_by_isbn(self, isbn: Isbn13) -> Book | None:
        return self._books.get(isbn.digits)

    async def count(self) -> int:
        return len(self._books)


def make_use_case(repo: BookRepository) -> CreateBook:
    return CreateBook(repo)


class TestCreateBookSuccess:
    @pytest.mark.asyncio
    async def test_creates_book_with_metadata_and_stock(self) -> None:
        repo = FakeRepository()
        use_case = make_use_case(repo)
        book = await use_case(
            isbn="978-3-16-148410-0",
            title="The Hobbit",
            author="J.R.R. Tolkien",
            genre="Fantasy",
            initial_stock=3,
        )
        assert book.isbn.digits == "9783161484100"
        assert book.title == "The Hobbit"
        assert book.stock == 3
        assert await repo.find_by_isbn(Isbn13("9783161484100")) is not None

    @pytest.mark.asyncio
    async def test_description_defaults_to_empty(self) -> None:
        use_case = make_use_case(FakeRepository())
        book = await use_case(
            isbn="978-3-16-148412-4",
            title="Emma",
            author="Jane Austen",
            genre="Novel",
            initial_stock=1,
        )
        assert book.description == ""

    @pytest.mark.asyncio
    async def test_zero_stock_is_accepted(self) -> None:
        use_case = make_use_case(FakeRepository())
        book = await use_case(
            isbn="978-0-13-468599-1",
            title="C",
            author="K&R",
            genre="Programming",
            initial_stock=0,
        )
        assert book.stock == 0


class TestCreateBookRejection:
    @pytest.mark.asyncio
    async def test_duplicate_isbn_raises_and_persists_nothing_new(self) -> None:
        repo = FakeRepository()
        await repo.save(
            Book(
                isbn=Isbn13("9783161484100"),
                title="Existing",
                author="A",
                genre="G",
                stock=1,
            )
        )
        use_case = make_use_case(repo)
        with pytest.raises(DuplicateIsbn):
            await use_case(
                isbn="978-3-16-148410-0",
                title="The Hobbit",
                author="J.R.R. Tolkien",
                genre="Fantasy",
                initial_stock=2,
            )
        stored = await repo.find_by_isbn(Isbn13("9783161484100"))
        assert stored is not None and stored.title == "Existing" and stored.stock == 1

    @pytest.mark.asyncio
    async def test_invalid_isbn_raises(self) -> None:
        use_case = make_use_case(FakeRepository())
        with pytest.raises(InvalidBookInput):
            await use_case(
                isbn="12345",
                title="The Hobbit",
                author="J.R.R. Tolkien",
                genre="Fantasy",
                initial_stock=3,
            )

    @pytest.mark.asyncio
    async def test_negative_stock_raises(self) -> None:
        use_case = make_use_case(FakeRepository())
        with pytest.raises(InvalidBookInput):
            await use_case(
                isbn="978-3-16-148410-0",
                title="The Hobbit",
                author="J.R.R. Tolkien",
                genre="Fantasy",
                initial_stock=-1,
            )

    @pytest.mark.asyncio
    async def test_missing_title_raises(self) -> None:
        use_case = make_use_case(FakeRepository())
        with pytest.raises(InvalidBookInput):
            await use_case(
                isbn="978-3-16-148410-0",
                title="",
                author="J.R.R. Tolkien",
                genre="Fantasy",
                initial_stock=3,
            )

    @pytest.mark.asyncio
    async def test_rejections_persist_nothing(self) -> None:
        repo = FakeRepository()
        use_case = make_use_case(repo)
        with pytest.raises(InvalidBookInput):
            await use_case(isbn="12345", title="T", author="A", genre="G", initial_stock=0)
        assert await repo.count() == 0
