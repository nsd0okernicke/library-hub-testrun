"""Step definitions for features/view_user_loans.feature (LOAN-3).

pytest-bdd 8 scopes step definitions per module, so this file is
self-contained: user and loan seeding go straight through the production
repository ports, and every request drives the production loan service app
(``create_app``) through HTTP on GET /loans.

pytest-bdd has no async support: steps are synchronous and run their async
work on the shared function-scoped ``loop`` fixture. Loan ids, user ids and
ISBNs appear quoted in plain scenarios and unquoted in scenario outlines,
so the step patterns use optional-quote regexes (``parsers.re``).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx
from pytest_bdd import given, parsers, scenarios, then, when

from loans.domain.loan import Loan, LoanStatus
from loans.domain.user import User
from loans.infrastructure.api.main import create_app as create_loan_app

scenarios("view_user_loans.feature")

LOAN_ENTRY_FIELDS = {"loan_id", "user_id", "isbn", "status", "due_date"}


def _client(
    context: dict[str, object],
    loop,
    loans_repository,
    loans_loan_repository,
    loan_events,
) -> httpx.AsyncClient:
    """Lazily build the production app + ASGI client for this scenario."""
    if "client" not in context:
        app = create_loan_app(loans_repository, loans_loan_repository, loan_events)
        context["app"] = app
        context["client"] = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://loans.test"
        )
    return context["client"]


def _get_loans(
    loop,
    context: dict[str, object],
    params: dict[str, str],
    loans_repository,
    loans_loan_repository,
    loan_events,
) -> None:
    """GET /loans with the given query params and record the response."""
    client = _client(context, loop, loans_repository, loans_loan_repository, loan_events)
    context["last_response"] = loop.run_until_complete(client.get("/loans", params=params))


@given("the loan service is running")
def loan_service_running(context: dict[str, object]) -> None:
    """Initialise per-scenario state (the app client is built lazily)."""
    context["responses"] = []


@given(
    parsers.re(
        r'a user with id "?(?P<user_id>[^"]+)"? and email "?(?P<email>[^"]+)"? '
        r"exists in the loan service"
    )
)
def user_exists(loop, context: dict[str, object], user_id: str, email: str, loans_repository):
    loop.run_until_complete(loans_repository.save(User(user_id=user_id, name=user_id, email=email)))


@given(
    parsers.re(
        r'a loan with id "?(?P<loan_id>[^"]+)"? for the user "?(?P<user_id>[^"]+)"? '
        r'and book "?(?P<isbn>[^"]+)"? is in status (?P<status>PENDING|ACTIVE|REJECTED) '
        r"created at (?P<created_at>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)"
    )
)
def seed_loan_in_status(
    loop,
    context: dict[str, object],
    loan_id: str,
    user_id: str,
    isbn: str,
    status: str,
    created_at: str,
    loans_loan_repository,
) -> None:
    """Persist a loan already in the named status with the given creation time."""
    loan = Loan(
        loan_id=loan_id,
        user_id=user_id,
        isbn=isbn,
        status=LoanStatus[status],
        created_at=datetime.fromisoformat(created_at.replace("Z", "+00:00")),
    )
    if status == "ACTIVE":
        loan.due_date = datetime.now(timezone.utc) + timedelta(days=28)
    loop.run_until_complete(loans_loan_repository.save(loan))


@when(parsers.re(r'the loans of the user "?(?P<user_id>[^"]+)"? are requested\s*$'))
def request_user_loans(
    loop,
    context: dict[str, object],
    user_id: str,
    loans_repository,
    loans_loan_repository,
    loan_events,
) -> None:
    """GET /loans?user_id=... and record the response."""
    _get_loans(
        loop, context, {"user_id": user_id}, loans_repository, loans_loan_repository, loan_events
    )


@when(
    parsers.re(
        r'the loans of the user "?(?P<user_id>[^"]+)"? are requested '
        r"with page (?P<page>\d+) and page_size (?P<page_size>\d+)"
    )
)
def request_user_loans_paginated(
    loop,
    context: dict[str, object],
    user_id: str,
    page: str,
    page_size: str,
    loans_repository,
    loans_loan_repository,
    loan_events,
) -> None:
    """GET /loans with explicit page/page_size and record the response."""
    _get_loans(
        loop,
        context,
        {"user_id": user_id, "page": page, "page_size": page_size},
        loans_repository,
        loans_loan_repository,
        loan_events,
    )


@when("the loans are requested without a user_id")
def request_loans_without_user(
    loop,
    context: dict[str, object],
    loans_repository,
    loans_loan_repository,
    loan_events,
) -> None:
    """GET /loans without any query parameters and record the response."""
    _get_loans(loop, context, {}, loans_repository, loans_loan_repository, loan_events)


@then(parsers.parse("the response has status {status}"), converters={"status": int})
def response_has_status(context: dict[str, object], status: int) -> None:
    response: httpx.Response = context["last_response"]
    assert (
        response.status_code == status
    ), f"expected {status}, got {response.status_code}: {response.text}"


@then(parsers.parse("the response's total is {total}"), converters={"total": int})
def response_total(context: dict[str, object], total: int) -> None:
    response: httpx.Response = context["last_response"]
    assert response.json()["total"] == total


@then(
    parsers.parse("the response's page is {page} and its page_size is {page_size}"),
    converters={"page": int, "page_size": int},
)
def response_paging(context: dict[str, object], page: int, page_size: int) -> None:
    response: httpx.Response = context["last_response"]
    body = response.json()
    assert body["page"] == page
    assert body["page_size"] == page_size


@then(parsers.re(r"the response's loan ids are exactly (?P<ids>.+) in that order"))
def response_loan_ids_in_order(context: dict[str, object], ids: str) -> None:
    """Assert the ordered, de-quoted list of loan ids in the response."""
    expected = [part.strip().strip('"').strip("'") for part in ids.split(",")]
    response: httpx.Response = context["last_response"]
    actual = [entry["loan_id"] for entry in response.json()["results"]]
    assert actual == expected, f"expected {expected}, got {actual}"


@then("the response's loan ids are empty")
def response_loan_ids_empty(context: dict[str, object]) -> None:
    response: httpx.Response = context["last_response"]
    assert response.json()["results"] == []


@then(
    parsers.re(
        r'the entry for the loan "?(?P<loan_id>[^",]+)"? has user_id "?(?P<user_id>[^",]+)"?, '
        r'isbn "?(?P<isbn>[^",]+)"?, status (?P<status>PENDING|ACTIVE|REJECTED) '
        r"and due date (?P<due_date>null|a timestamp)"
    )
)
def entry_carries_current_state(
    context: dict[str, object],
    loan_id: str,
    user_id: str,
    isbn: str,
    status: str,
    due_date: str,
) -> None:
    """Assert one page entry carries the seeded loan's current state."""
    response: httpx.Response = context["last_response"]
    entries = response.json()["results"]
    matches = [entry for entry in entries if entry["loan_id"] == loan_id]
    assert len(matches) == 1, f"expected exactly one entry for {loan_id}, got {len(matches)}"
    entry = matches[0]
    assert entry["user_id"] == user_id
    assert entry["isbn"] == isbn
    assert entry["status"] == status
    value = entry["due_date"]
    if due_date == "null":
        assert value is None, f"expected due_date null, got {value!r}"
    else:
        assert value is not None, "expected a due-date timestamp, got null"
        datetime.fromisoformat(value)


@then("every entry contains exactly the fields loan_id, user_id, isbn, status and due_date")
def every_entry_has_exactly_the_fields(context: dict[str, object]) -> None:
    response: httpx.Response = context["last_response"]
    entries = response.json()["results"]
    assert entries, "expected at least one entry"
    for entry in entries:
        assert (
            set(entry.keys()) == LOAN_ENTRY_FIELDS
        ), f"entry {entry['loan_id']} has fields {sorted(entry.keys())}"
