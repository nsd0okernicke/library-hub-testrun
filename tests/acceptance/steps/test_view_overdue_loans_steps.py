"""Step definitions for features/view_overdue_loans.feature (LOAN-5).

pytest-bdd 8 scopes step definitions per module, so this file is
self-contained: user and loan seeding go straight through the production
repository ports, and every request drives the production loan service app
(``create_app``) through HTTP on GET /loans/overdue.

pytest-bdd has no async support: steps are synchronous and run their async
work on the shared function-scoped ``loop`` fixture. The scenario "now" is
frozen once per scenario and wired into the app as its clock, so relative
due dates ("3 days in the past", "now", "5 days in the future") are
evaluated against exactly the moment the overdue check uses. Loan ids, user
ids and ISBNs appear quoted in plain scenarios and unquoted in scenario
outlines, so the step patterns use optional-quote regexes (``parsers.re``).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx
from pytest_bdd import given, parsers, scenarios, then, when

from loans.domain.loan import Loan, LoanStatus
from loans.domain.user import User
from loans.infrastructure.api.main import create_app as create_loan_app

scenarios("view_overdue_loans.feature")

LOAN_ENTRY_FIELDS = {"loan_id", "user_id", "isbn", "status", "due_date"}


def _client(
    context: dict[str, object],
    loop,
    loans_repository,
    loans_loan_repository,
    loan_events,
) -> httpx.AsyncClient:
    """Lazily build the production app (with the frozen clock) + ASGI client."""
    if "client" not in context:
        app = create_loan_app(
            loans_repository,
            loans_loan_repository,
            loan_events,
            clock=lambda: context["now"],
        )
        context["app"] = app
        context["client"] = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://loans.test"
        )
    return context["client"]


def _get_overdue(
    loop,
    context: dict[str, object],
    params: dict[str, str],
    loans_repository,
    loans_loan_repository,
    loan_events,
) -> None:
    """GET /loans/overdue with the given query params and record the response."""
    client = _client(context, loop, loans_repository, loans_loan_repository, loan_events)
    context["last_response"] = loop.run_until_complete(client.get("/loans/overdue", params=params))


@given("the loan service is running")
def loan_service_running(context: dict[str, object]) -> None:
    """Freeze the scenario's "now" (the app's clock) and start per-scenario state."""
    context["responses"] = []
    context["now"] = datetime.now(timezone.utc)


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
        r'and book "?(?P<isbn>[^"]+)"? is in status (?P<status>ACTIVE|RETURNED) '
        r"with due date (?P<due>now|\d+ days? in the (?:past|future))"
    )
)
def seed_loan_with_due_date(
    loop,
    context: dict[str, object],
    loan_id: str,
    user_id: str,
    isbn: str,
    status: str,
    due: str,
    loans_loan_repository,
) -> None:
    """Persist a loan in the named status with a due date relative to "now"."""
    now: datetime = context["now"]
    if due == "now":
        due_date = now
    else:
        days = int(due.split(" ")[0])
        sign = -1 if "past" in due else 1
        due_date = now + sign * timedelta(days=days)
    loan = Loan(
        loan_id=loan_id,
        user_id=user_id,
        isbn=isbn,
        status=LoanStatus[status],
        due_date=due_date,
        created_at=now - timedelta(days=30),
    )
    loop.run_until_complete(loans_loan_repository.save(loan))


@given(
    parsers.re(
        r'a loan with id "?(?P<loan_id>[^"]+)"? for the user "?(?P<user_id>[^"]+)"? '
        r'and book "?(?P<isbn>[^"]+)"? is in status (?P<status>PENDING|REJECTED)'
    )
)
def seed_loan_without_due_date(
    loop,
    context: dict[str, object],
    loan_id: str,
    user_id: str,
    isbn: str,
    status: str,
    loans_loan_repository,
) -> None:
    """Persist a PENDING or REJECTED loan carrying no due date."""
    now: datetime = context["now"]
    loan = Loan(
        loan_id=loan_id,
        user_id=user_id,
        isbn=isbn,
        status=LoanStatus[status],
        created_at=now - timedelta(days=30),
    )
    loop.run_until_complete(loans_loan_repository.save(loan))


@when("the overdue loans are requested")
def request_overdue_loans(
    loop, context: dict[str, object], loans_repository, loans_loan_repository, loan_events
) -> None:
    """GET /loans/overdue and record the response."""
    _get_overdue(loop, context, {}, loans_repository, loans_loan_repository, loan_events)


@when(
    parsers.re(
        r"the overdue loans are requested with page (?P<page>\d+) "
        r"and page_size (?P<page_size>\d+)"
    )
)
def request_overdue_loans_paginated(
    loop,
    context: dict[str, object],
    page: str,
    page_size: str,
    loans_repository,
    loans_loan_repository,
    loan_events,
) -> None:
    """GET /loans/overdue with explicit page/page_size and record the response."""
    _get_overdue(
        loop,
        context,
        {"page": page, "page_size": page_size},
        loans_repository,
        loans_loan_repository,
        loan_events,
    )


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
        r'isbn "?(?P<isbn>[^",]+)"?, status (?P<status>PENDING|ACTIVE|REJECTED|RETURNED) '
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
