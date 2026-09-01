"""Unit tests for the Book domain entity (CAT-3)."""

import pytest

from catalog.domain.book import Book, InvalidBookField
from catalog.domain.isbn import Isbn13


def make_book(**overrides: object) -> Book:
    """Build a valid book, overriding single fields per test."""
    base: dict[str, object] = {
        "isbn": Isbn13("978-3-16-148410-0"),
        "title": "The Hobbit",
        "author": "J.R.R. Tolkien",
        "genre": "Fantasy",
        "description": "",
        "stock": 3,
    }
    base.update(overrides)
    return Book(**base)


class TestBookCreation:
    def test_valid_book(self) -> None:
        book = make_book()
        assert book.isbn.digits == "9783161484100"
        assert book.title == "The Hobbit"
        assert book.stock == 3

    def test_zero_stock_is_allowed(self) -> None:
        assert make_book(stock=0).stock == 0

    def test_description_defaults_to_empty(self) -> None:
        b = Book(
            isbn=Isbn13("978-3-16-148410-0"),
            title="T",
            author="A",
            genre="G",
            stock=0,
        )
        assert b.description == ""


class TestBookValidation:
    @pytest.mark.parametrize(
        "overrides",
        [
            {"title": ""},
            {"author": ""},
            {"genre": ""},
            {"stock": -1},
        ],
    )
    def test_rejects_invalid_fields(self, overrides: dict[str, object]) -> None:
        with pytest.raises(InvalidBookField):
            make_book(**overrides)
