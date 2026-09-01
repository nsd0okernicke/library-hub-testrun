"""Step definitions for features/get_book_by_isbn.feature (CAT-5).

Every step drives the production app (``create_app``) through HTTP. The
``client`` / ``repository`` / ``loop`` fixtures come from ``conftest.py``.
pytest-bdd 8 has no async support, so steps are synchronous and run their
async work on the shared function-scoped ``loop`` fixture (which the async
resources were created on). pytest-bdd keeps step registries per module,
so the shared ``the catalog service is running`` step is re-registered
here as well. ISBNs appear quoted in plain scenarios and unquoted in
scenario outlines, so isbn parameters use optional-quote regexes.
"""

from __future__ import annotations

import asyncio

import httpx
from pytest_bdd import given, parsers, scenarios, then, when

from catalog.domain.book import Book
from catalog.domain.isbn import Isbn13

scenarios("get_book_by_isbn.feature")


@given("the catalog service is running")
def catalog_running(context: dict[str, object], client: httpx.AsyncClient) -> None:
    context["client"] = client


@given(
    parsers.re(
        r'a book with isbn "?(?P<isbn>[^",]+)"?, title "(?P<title>[^"]+)", '
        r'author "(?P<author>[^"]+)", genre "(?P<genre>[^"]+)"'
        r'(?:, description "(?P<description>[^"]+)")? '
        r"and stock (?P<stock>\d+) exists in the catalog"
    )
)
def book_exists(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    isbn: str,
    title: str,
    author: str,
    genre: str,
    stock: int,
    description: str | None,
    repository,
) -> None:
    loop.run_until_complete(
        repository.save(
            Book(
                isbn=Isbn13(isbn),
                title=title,
                author=author,
                genre=genre,
                description=description or "",
                stock=int(stock),
            )
        )
    )


@when(parsers.re(r'a book is retrieved by isbn "?(?P<isbn>[^",]+)"?'))
def retrieve_book(loop: asyncio.AbstractEventLoop, context: dict[str, object], isbn: str) -> None:
    client: httpx.AsyncClient = context["client"]
    context["last_response"] = loop.run_until_complete(client.get(f"/books/{isbn}"))


@then(parsers.parse("the response has status {status}"), converters={"status": int})
def response_status(context: dict[str, object], status: int) -> None:
    response: httpx.Response = context["last_response"]
    assert (
        response.status_code == status
    ), f"expected {status}, got {response.status_code}: {response.text}"


@then(parsers.parse('the response contains title "{title}", author "{author}" and genre "{genre}"'))
def response_metadata(context: dict[str, object], title: str, author: str, genre: str) -> None:
    body: dict[str, object] = context["last_response"].json()  # type: ignore[union-attr]
    assert body["title"] == title, f"expected title {title!r}, got {body['title']!r}"
    assert body["author"] == author, f"expected author {author!r}, got {body['author']!r}"
    assert body["genre"] == genre, f"expected genre {genre!r}, got {body['genre']!r}"


@then(parsers.parse("the response's stock count is {stock}"), converters={"stock": int})
def response_stock(context: dict[str, object], stock: int) -> None:
    body: dict[str, object] = context["last_response"].json()  # type: ignore[union-attr]
    assert body["stock"] == stock, f"expected stock {stock}, got {body['stock']}"


@then(parsers.parse('the response\'s isbn is "{isbn}"'))
def response_isbn(context: dict[str, object], isbn: str) -> None:
    body: dict[str, object] = context["last_response"].json()  # type: ignore[union-attr]
    assert body["isbn"] == isbn, f"expected isbn {isbn!r}, got {body['isbn']!r}"


@then("the response's description is empty")
def response_description_empty(context: dict[str, object]) -> None:
    body: dict[str, object] = context["last_response"].json()  # type: ignore[union-attr]
    assert body["description"] == "", f"expected empty description, got {body['description']!r}"


@then(parsers.parse('the response\'s description is "{description}"'))
def response_description(context: dict[str, object], description: str) -> None:
    body: dict[str, object] = context["last_response"].json()  # type: ignore[union-attr]
    assert (
        body["description"] == description
    ), f"expected description {description!r}, got {body['description']!r}"
