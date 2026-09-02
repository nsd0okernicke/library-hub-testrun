"""Step definitions for features/increase_stock_on_book_return.feature (CAT-4).

HTTP assertions drive the production app (``create_app``) through the
``client`` fixture; event delivery drives the production
:class:`BookReturned` handler exposed on ``app.state`` — the same entry
point a broker consumer calls. The ``client`` / ``app`` / ``repository`` /
``loop`` fixtures come from ``conftest.py``. pytest-bdd 8 has no async
support, so steps are synchronous and run their async work on the shared
function-scoped ``loop`` fixture. ISBNs appear quoted in plain scenarios
and unquoted in scenario outlines, so isbn parameters use optional-quote
regexes.
"""

from __future__ import annotations

import asyncio

import httpx
from pytest_bdd import given, parsers, scenarios, then, when

from catalog.domain.book import Book
from catalog.domain.isbn import Isbn13

scenarios("increase_stock_on_book_return.feature")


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


@when(
    parsers.re(
        r'a BookReturned event with isbn "?(?P<isbn>[^",]+)"? and loan id '
        r'"?(?P<loan_id>[^",]+)"? is delivered'
    )
)
def deliver_book_returned(
    loop: asyncio.AbstractEventLoop, context: dict[str, object], isbn: str, loan_id: str, app
) -> None:
    handler = app.state.book_returned
    assert handler is not None, "catalog app is not wired with a BookReturned handler"
    context["last_isbn"] = isbn
    context["last_loan_id"] = loan_id
    loop.run_until_complete(handler(isbn, loan_id))


@when("the same BookReturned event is delivered again")
def deliver_same_book_returned(
    loop: asyncio.AbstractEventLoop, context: dict[str, object], app
) -> None:
    handler = app.state.book_returned
    assert handler is not None, "catalog app is not wired with a BookReturned handler"
    loop.run_until_complete(handler(str(context["last_isbn"]), str(context["last_loan_id"])))


@then(parsers.re(r'the available stock of book "?(?P<isbn>[^",]+)"? is (?P<stock>\d+)'))
def available_stock(
    loop: asyncio.AbstractEventLoop, context: dict[str, object], isbn: str, stock: int
) -> None:
    client: httpx.AsyncClient = context["client"]
    response = loop.run_until_complete(client.get(f"/books/{isbn}"))
    assert response.status_code == 200, f"expected 200, got {response.status_code}: {response.text}"
    body: dict[str, object] = response.json()
    assert body["stock"] == int(stock), f"expected stock {stock}, got {body['stock']!r}"


@when(parsers.re(r'the availability of book "?(?P<isbn>[^",]+)"? is checked'))
def check_availability(
    loop: asyncio.AbstractEventLoop, context: dict[str, object], isbn: str
) -> None:
    client: httpx.AsyncClient = context["client"]
    context["last_response"] = loop.run_until_complete(client.get(f"/books/{isbn}/availability"))


@then(parsers.parse("the response has status {status}"), converters={"status": int})
def response_status(context: dict[str, object], status: int) -> None:
    response: httpx.Response = context["last_response"]
    assert (
        response.status_code == status
    ), f"expected {status}, got {response.status_code}: {response.text}"


@then(parsers.parse("the response's available count is {stock}"), converters={"stock": int})
def response_available_count(context: dict[str, object], stock: int) -> None:
    body: dict[str, object] = context["last_response"].json()  # type: ignore[union-attr]
    assert (
        body["available_count"] == stock
    ), f"expected available_count {stock}, got {body['available_count']!r}"
