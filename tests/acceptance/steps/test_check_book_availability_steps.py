"""Step definitions for features/check_book_availability.feature (CAT-2).

Every step drives the production app (``create_app``) through HTTP. The
``client`` / ``repository`` / ``loop`` fixtures come from ``conftest.py``.
pytest-bdd 8 has no async support, so steps are synchronous and run their
async work on the shared function-scoped ``loop`` fixture. pytest-bdd keeps
step registries per module, so the shared ``the catalog service is running``,
book-exists, status and ISBN steps are re-registered here as well.

ISBNs appear quoted in plain scenarios and unquoted in scenario outlines,
so isbn parameters use optional-quote regexes.
"""

from __future__ import annotations

import asyncio

import httpx
from pytest_bdd import given, parsers, scenarios, then, when

from catalog.domain.book import Book
from catalog.domain.isbn import Isbn13

scenarios("check_book_availability.feature")


@given("the catalog service is running")
def catalog_running(context: dict[str, object], client: httpx.AsyncClient) -> None:
    context["client"] = client


@given(
    parsers.re(
        r'a book with isbn "?(?P<isbn>[^",]+)"?, title "(?P<title>[^"]+)", '
        r'author "(?P<author>[^"]+)", genre "(?P<genre>[^"]+)"'
        r"(?:, description \"(?P<description>[^\"]+)\")? "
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


@when(parsers.re(r'the availability of book "?(?P<isbn>[^",]+)"? is checked'))
def check_availability(
    loop: asyncio.AbstractEventLoop, context: dict[str, object], isbn: str
) -> None:
    client: httpx.AsyncClient = context["client"]
    context["last_response"] = loop.run_until_complete(
        client.get(f"/books/{isbn}/availability")
    )


@then(parsers.parse("the response has status {status}"), converters={"status": int})
def response_status(context: dict[str, object], status: int) -> None:
    response: httpx.Response = context["last_response"]
    assert (
        response.status_code == status
    ), f"expected {status}, got {response.status_code}: {response.text}"


@then(parsers.re(r'the response\'s isbn is "?(?P<isbn>[^",]+)"?'))
def response_isbn(context: dict[str, object], isbn: str) -> None:
    body: dict[str, object] = context["last_response"].json()  # type: ignore[union-attr]
    assert body["isbn"] == isbn, f"expected isbn {isbn!r}, got {body['isbn']!r}"


@then(parsers.parse("the response's available count is {stock}"), converters={"stock": int})
def response_available_count(context: dict[str, object], stock: int) -> None:
    body: dict[str, object] = context["last_response"].json()  # type: ignore[union-attr]
    assert (
        body["available_count"] == stock
    ), f"expected available_count {stock}, got {body['available_count']!r}"


@then("the response contains exactly the fields isbn and available_count")
def response_exactly_two_fields(context: dict[str, object]) -> None:
    body: dict[str, object] = context["last_response"].json()  # type: ignore[union-attr]
    assert (
        set(body) == {"isbn", "available_count"}
    ), f"expected exactly isbn and available_count, got {sorted(body)}"
