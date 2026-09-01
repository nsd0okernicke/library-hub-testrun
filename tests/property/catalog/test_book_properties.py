"""Property tests for the Book domain entity (CAT-3 invariants)."""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from catalog.domain.book import Book, InvalidBookField
from catalog.domain.isbn import Isbn13


def valid_isbn13() -> str:
    """A fixed valid ISBN-13 (check digit correct)."""
    return "9783161484100"


text_nonempty = st.text(min_size=1).filter(lambda s: s.strip())
text_any = st.text(min_size=0, max_size=50)
stock_values = st.integers(min_value=0, max_value=10_000)


class TestBookProperties:
    @given(title=text_nonempty, author=text_nonempty, genre=text_nonempty, stock=stock_values)
    @settings(max_examples=100)
    def test_valid_inputs_always_construct(
        self, title: str, author: str, genre: str, stock: int
    ) -> None:
        book = Book(
            isbn=Isbn13(valid_isbn13()),
            title=title,
            author=author,
            genre=genre,
            stock=stock,
        )
        assert book.title == title
        assert book.stock == stock

    @given(title=text_nonempty, author=text_nonempty, genre=text_nonempty)
    @settings(max_examples=50)
    def test_description_defaults_to_empty(self, title: str, author: str, genre: str) -> None:
        book = Book(
            isbn=Isbn13(valid_isbn13()),
            title=title,
            author=author,
            genre=genre,
        )
        assert book.description == ""

    @given(text=text_any)
    @settings(max_examples=100)
    def test_empty_or_blank_required_fields_rejected(self, text: str) -> None:
        if text.strip():
            return  # valid; nothing to reject
        with pytest.raises(InvalidBookField):
            Book(
                isbn=Isbn13(valid_isbn13()),
                title=text,
                author="A",
                genre="G",
            )

    @given(stock=st.integers(max_value=-1))
    @settings(max_examples=50)
    def test_negative_stock_rejected(self, stock: int) -> None:
        with pytest.raises(InvalidBookField):
            Book(
                isbn=Isbn13(valid_isbn13()),
                title="T",
                author="A",
                genre="G",
                stock=stock,
            )


def _valid_prefix_check_digit(prefix: str) -> str:
    total = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(prefix))
    return str((10 - total % 10) % 10)


# Re-export for potential reuse in other property tests.
__all__ = ["TestBookProperties", "valid_isbn13", "_valid_prefix_check_digit"]
