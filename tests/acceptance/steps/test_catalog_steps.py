"""Step definitions for features/create_book.feature (CAT-3).

Every step drives the production app (``create_app``) through HTTP and
asserts state through the ``BookRepository`` port. The ``client`` /
``repository`` / ``loop`` fixtures come from ``conftest.py``.
pytest-bdd 8 has no async support, so steps are synchronous and run their
async work on the shared function-scoped ``loop`` fixture (which the async
resources were created on). ISBNs appear quoted in plain scenarios and
unquoted in the scenario outline, so isbn parameters use optional-quote
regexes (``parsers.re``).
"""

from __future__ import annotations

import asyncio

import httpx
from pytest_bdd import given, parsers, scenarios, then, when

from catalog.domain.book import Book
from catalog.domain.isbn import InvalidIsbn, Isbn13

scenarios("create_book.feature")


def _payload(
    isbn: str, title: str | None, author: str, genre: str, stock: int
) -> dict[str, object]:
    """Build the POST /books body; a None title is omitted entirely."""
    body: dict[str, object] = {
        "isbn": isbn,
        "author": author,
        "genre": genre,
        "initial_stock": stock,
    }
    if title is not None:
        body["title"] = title
    return body


@given("the catalog service is running")
def catalog_running(context: dict[str, object], client: httpx.AsyncClient) -> None:
    context["client"] = client


@when(
    parsers.re(
        r'a book is created with isbn "?(?P<isbn>[^",]+)"?, '
        r'title "(?P<title>[^"]+)", author "(?P<author>[^"]+)", '
        r'genre "(?P<genre>[^"]+)" and initial stock (?P<stock>-?\d+)'
    )
)
def create_book(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    isbn: str,
    title: str,
    author: str,
    genre: str,
    stock: int,
) -> None:
    client: httpx.AsyncClient = context["client"]
    context["isbn"] = isbn
    context["last_response"] = loop.run_until_complete(
        client.post("/books", json=_payload(isbn, title, author, genre, stock))
    )


@when(
    parsers.re(
        r'a book is created with isbn "?(?P<isbn>[^",]+)"?, '
        r'author "(?P<author>[^"]+)", '
        r'genre "(?P<genre>[^"]+)" and initial stock (?P<stock>-?\d+) without a title'
    )
)
def create_book_without_title(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    isbn: str,
    author: str,
    genre: str,
    stock: int,
) -> None:
    client: httpx.AsyncClient = context["client"]
    context["isbn"] = isbn
    context["last_response"] = loop.run_until_complete(
        client.post("/books", json=_payload(isbn, None, author, genre, stock))
    )


@given(parsers.parse('a book with isbn "{isbn}" exists in the catalog'))
def existing_book(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    isbn: str,
    repository,
) -> None:
    loop.run_until_complete(
        repository.save(
            Book(
                isbn=Isbn13(isbn),
                title="Existing Book",
                author="Some Author",
                genre="Mystery",
                description="",
                stock=1,
            )
        )
    )


@then(parsers.re(r'the catalog contains a book with isbn "?(?P<isbn>[^"]+)"?'))
def catalog_contains_isbn(
    loop: asyncio.AbstractEventLoop, context: dict[str, object], isbn: str, repository
) -> None:
    found = loop.run_until_complete(repository.find_by_isbn(Isbn13(isbn)))
    assert found is not None, f"expected book {isbn} in catalog"


@then(parsers.parse("the book's stock count is {stock}"), converters={"stock": int})
def book_stock(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    stock: int,
    repository,
) -> None:
    isbn = str(context["isbn"])
    found = loop.run_until_complete(repository.find_by_isbn(Isbn13(isbn)))
    assert found is not None, f"expected book {isbn} in catalog"
    assert found.stock == stock, f"expected stock {stock}, got {found.stock}"


@then("the book's description is empty")
def book_description_empty(
    loop: asyncio.AbstractEventLoop, context: dict[str, object], repository
) -> None:
    found = loop.run_until_complete(repository.find_by_isbn(Isbn13(str(context["isbn"]))))
    assert found is not None
    assert found.description == ""


@then(parsers.parse("the creation is rejected with status {status}"), converters={"status": int})
def rejected_with_status(context: dict[str, object], status: int) -> None:
    response: httpx.Response = context["last_response"]
    assert (
        response.status_code == status
    ), f"expected {status}, got {response.status_code}: {response.text}"


@then(parsers.re(r'the catalog still contains exactly one book with isbn "?(?P<isbn>[^"]+)"?'))
def exactly_one_book(
    loop: asyncio.AbstractEventLoop, context: dict[str, object], isbn: str, repository
) -> None:
    found = loop.run_until_complete(repository.find_by_isbn(Isbn13(isbn)))
    assert found is not None, f"expected book {isbn} in catalog"
    assert loop.run_until_complete(repository.count()) == 1, "expected exactly one book in catalog"


@then(parsers.re(r'the catalog contains no book with isbn "?(?P<isbn>[^"]+)"?'))
def no_book(
    loop: asyncio.AbstractEventLoop, context: dict[str, object], isbn: str, repository
) -> None:
    # Invalid ISBNs (e.g. "12345") cannot be looked up as ISBN-13, so the
    # catalog must be empty in total in that case.
    try:
        found = loop.run_until_complete(repository.find_by_isbn(Isbn13(isbn)))
    except InvalidIsbn:
        assert loop.run_until_complete(repository.count()) == 0, "expected an empty catalog"
        return
    assert found is None, f"expected no book {isbn} in catalog"
