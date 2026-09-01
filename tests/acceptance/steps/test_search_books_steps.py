"""Step definitions for features/search_books.feature (CAT-1).

Every step drives the production app (``create_app``) through HTTP. The
``client`` / ``repository`` / ``loop`` fixtures come from ``conftest.py``.
pytest-bdd 8 has no async support, so steps are synchronous and run their
async work on the shared function-scoped ``loop`` fixture. pytest-bdd keeps
step registries per module, so the shared ``the catalog service is running``
and ``the response has status`` steps are re-registered here as well.

All ``a search with ...`` variants (single filter + "no other filters",
several filters, no filters + pagination, no filters + no pagination) are
matched by one regex so the feature's phrasings all resolve to a single
GET /books request.
"""

from __future__ import annotations

import asyncio
import re

import httpx
from pytest_bdd import given, parsers, scenarios, then, when
from sqlalchemy import text

from catalog.domain.book import Book
from catalog.domain.isbn import Isbn13

scenarios("search_books.feature")

_SEARCH_RE = (
    r"a search with "
    r"(?P<filters>(?:"
    r'title "(?P<title>[^"]+)"(?:, | and )?'
    r"|author \"(?P<author>[^\"]+)\"(?:, | and )?"
    r'|genre "(?P<genre>[^"]+)"(?:, | and )?'
    r"))*"
    r"(?:"
    r"no other filters"
    r"|no filters(?:, page (?P<page>\d+) and page_size (?P<page_size>\d+)| and no pagination)"
    r"|, page (?P<page2>\d+) and page_size (?P<page_size2>\d+)"
    r")?"
    r"\Z"
)


@given("the catalog service is running")
def catalog_running(context: dict[str, object], client: httpx.AsyncClient) -> None:
    context["client"] = client


@given(parsers.parse("the catalog contains exactly these books:"))
def catalog_contains_books(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    datatable: list[list[str]],
    repository,
) -> None:
    header, *data_rows = datatable
    for row in data_rows:
        record = dict(zip(header, row, strict=True))
        loop.run_until_complete(
            repository.save(
                Book(
                    isbn=Isbn13(record["isbn"]),
                    title=record["title"],
                    author=record["author"],
                    genre=record["genre"],
                    description="",
                    stock=int(record["stock"]),
                )
            )
        )


@given("the catalog has been emptied")
def catalog_emptied(
    loop: asyncio.AbstractEventLoop, context: dict[str, object], catalog_engine
) -> None:
    async def _empty() -> None:
        async with catalog_engine.begin() as conn:
            await conn.execute(text("TRUNCATE books RESTART IDENTITY CASCADE"))

    loop.run_until_complete(_empty())


@given(parsers.re(_SEARCH_RE))
def perform_search(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    title: str | None = None,
    author: str | None = None,
    genre: str | None = None,
    page: str | None = None,
    page_size: str | None = None,
    page2: str | None = None,
    page_size2: str | None = None,
) -> None:
    """Run a GET /books with whichever filters and paging the phrasing gave."""
    client: httpx.AsyncClient = context["client"]
    params: dict[str, object] = {}
    for name, value in (("title", title), ("author", author), ("genre", genre)):
        if value is not None:
            params[name] = value
    page = page or page2
    page_size = page_size or page_size2
    if page is not None:
        params["page"] = int(page)
    if page_size is not None:
        params["page_size"] = int(page_size)
    context["last_response"] = loop.run_until_complete(client.get("/books", params=params or None))


@when("a search is performed with no filters")
def search_with_no_filters(loop: asyncio.AbstractEventLoop, context: dict[str, object]) -> None:
    client: httpx.AsyncClient = context["client"]
    context["last_response"] = loop.run_until_complete(client.get("/books"))


@then(parsers.parse("the response has status {status}"), converters={"status": int})
def response_status(context: dict[str, object], status: int) -> None:
    response: httpx.Response = context["last_response"]
    assert (
        response.status_code == status
    ), f"expected {status}, got {response.status_code}: {response.text}"


@then(parsers.parse("the response's total is {total}"), converters={"total": int})
def response_total(context: dict[str, object], total: int) -> None:
    body: dict[str, object] = context["last_response"].json()  # type: ignore[union-attr]
    assert body["total"] == total, f"expected total {total}, got {body['total']}"


@then(
    parsers.parse("the response's page is {page} and its page_size is {page_size}"),
    converters={"page": int, "page_size": int},
)
def response_paging(context: dict[str, object], page: int, page_size: int) -> None:
    body: dict[str, object] = context["last_response"].json()  # type: ignore[union-attr]
    assert body["page"] == page, f"expected page {page}, got {body['page']}"
    assert (
        body["page_size"] == page_size
    ), f"expected page_size {page_size}, got {body['page_size']}"


@then(parsers.re(r'the results are exactly (?P<titles>(?:"[^"]*"(?:, )*)+) in that order'))
def results_in_order(context: dict[str, object], titles: str) -> None:
    body: dict[str, object] = context["last_response"].json()  # type: ignore[union-attr]
    expected = re.findall(r'"([^"]*)"', titles)
    actual = [entry["title"] for entry in body["results"]]
    assert actual == expected, f"expected results {expected}, got {actual}"


@then("the results are empty")
def results_empty(context: dict[str, object]) -> None:
    body: dict[str, object] = context["last_response"].json()  # type: ignore[union-attr]
    assert body["results"] == [], f"expected no results, got {body['results']}"


@then(
    parsers.re(
        r'the entry for "(?P<title>[^"]+)" has isbn "(?P<isbn>[^"]+)", '
        r'author "(?P<author>[^"]+)", genre "(?P<genre>[^"]+)" '
        r"and stock count (?P<stock>\d+)"
    )
)
def entry_metadata(
    context: dict[str, object], title: str, isbn: str, author: str, genre: str, stock: str
) -> None:
    body: dict[str, object] = context["last_response"].json()  # type: ignore[union-attr]
    entries = body["results"]
    match = [entry for entry in entries if entry["title"] == title]
    assert match, f"expected an entry titled {title!r} in {entries}"
    entry = match[0]
    assert entry["isbn"] == isbn, f"expected isbn {isbn!r}, got {entry['isbn']!r}"
    assert entry["author"] == author, f"expected author {author!r}, got {entry['author']!r}"
    assert entry["genre"] == genre, f"expected genre {genre!r}, got {entry['genre']!r}"
    assert entry["stock"] == int(stock), f"expected stock {stock}, got {entry['stock']}"
