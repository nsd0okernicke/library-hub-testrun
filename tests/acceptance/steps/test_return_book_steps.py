"""Step definitions for features/return_book.feature (LOAN-4).

Return requests drive the production loan service app (``create_app``)
through HTTP on POST /loans/{loan_id}/return. State assertions go through
the ``LoanRepository`` port and the in-memory :class:`InMemoryEventPublisher`
event log.

The app is built lazily per scenario (``_client``), matching the other loan
service step modules.

pytest-bdd has no async support: steps are synchronous and run their async
work on the shared function-scoped ``loop`` fixture. Loan ids, user ids,
ISBNs and emails appear quoted in plain scenarios and unquoted in scenario
outlines, so the step patterns use optional-quote regexes (``parsers.re``).
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import httpx
from pytest_bdd import given, parsers, scenarios, then, when

from loans.domain.loan import Loan, LoanStatus
from loans.domain.user import User
from loans.infrastructure.api.main import create_app as create_loan_app

scenarios("return_book.feature")

LOAN_RESPONSE_FIELDS = {"loan_id", "user_id", "isbn", "status", "due_date"}


def _client(
    context: dict[str, object],
    loop: asyncio.AbstractEventLoop,
    loans_repository,
    loans_loan_repository,
    loan_events,
) -> httpx.AsyncClient:
    """Lazily build the production app + ASGI client for this scenario."""
    if "client" not in context:
        app = create_loan_app(
            loans_repository, loans_loan_repository, loan_events, due_date_term_days=28
        )
        context["app"] = app
        context["client"] = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://loans.test"
        )
    return context["client"]


def _return_loan(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    loan_id: str,
    loans_repository,
    loans_loan_repository,
    loan_events,
) -> None:
    """POST /loans/{loan_id}/return and record the response in ``context``."""
    client = _client(context, loop, loans_repository, loans_loan_repository, loan_events)
    context["last_response"] = loop.run_until_complete(client.post(f"/loans/{loan_id}/return"))


def _seed_loan(
    loop: asyncio.AbstractEventLoop,
    loan_id: str,
    user_id: str,
    isbn: str,
    status: str,
    due_date: datetime | None,
    loans_loan_repository,
) -> None:
    """Persist a loan already in the named status (ACTIVE carries a due date)."""
    loan = Loan(loan_id=loan_id, user_id=user_id, isbn=isbn, status=LoanStatus[status])
    loan.due_date = due_date
    loop.run_until_complete(loans_loan_repository.save(loan))


@given("the loan service is running")
def loan_service_running(context: dict[str, object]) -> None:
    """Initialise per-scenario state (the app client is built lazily)."""
    context["responses"] = []


@given(
    parsers.re(
        r'a user with id "?(?P<user_id>[^",]+)"? and email "?(?P<email>[^",]+)"? '
        r"exists in the loan service"
    )
)
def user_exists(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    user_id: str,
    email: str,
    loans_repository,
) -> None:
    loop.run_until_complete(loans_repository.save(User(user_id=user_id, name=user_id, email=email)))


@given(
    parsers.re(
        r'a loan with id "?(?P<loan_id>[^",]+)"? for the user "?(?P<user_id>[^",]+)"? '
        r'and book "?(?P<isbn>[^",]+)"? is in status ACTIVE '
        r"with due date (?P<days>\d+) days (?P<position>in the future|in the past)"
    )
)
def seed_active_loan_with_due_date(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    loan_id: str,
    user_id: str,
    isbn: str,
    days: int,
    position: str,
    loans_loan_repository,
) -> None:
    """Seed an ACTIVE loan whose due date is N days in the future or past."""
    offset = timedelta(days=int(days))
    due_date = (
        datetime.now(timezone.utc) + offset
        if position == "in the future"
        else datetime.now(timezone.utc) - offset
    )
    _seed_loan(loop, loan_id, user_id, isbn, "ACTIVE", due_date, loans_loan_repository)


@given(
    parsers.re(
        r'a loan with id "?(?P<loan_id>[^",]+)"? for the user "?(?P<user_id>[^",]+)"? '
        r'and book "?(?P<isbn>[^",]+)"? is in status '
        r"(?P<status>PENDING|REJECTED|RETURNED)"
    )
)
def seed_loan_in_status(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    loan_id: str,
    user_id: str,
    isbn: str,
    status: str,
    loans_loan_repository,
) -> None:
    """Persist a loan already in the named (non-ACTIVE) status."""
    _seed_loan(loop, loan_id, user_id, isbn, status, None, loans_loan_repository)


@when(parsers.re(r'the loan "?(?P<loan_id>[^",]+)"? is returned'))
def return_loan(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    loan_id: str,
    loans_repository,
    loans_loan_repository,
    loan_events,
) -> None:
    _return_loan(loop, context, loan_id, loans_repository, loans_loan_repository, loan_events)


@then(parsers.parse("the response has status {status}"), converters={"status": int})
def response_has_status(context: dict[str, object], status: int) -> None:
    response: httpx.Response = context["last_response"]
    assert (
        response.status_code == status
    ), f"expected {status}, got {response.status_code}: {response.text}"


@then(parsers.parse("the response's loan_id is {loan_id}"))
def response_loan_id(context: dict[str, object], loan_id: str) -> None:
    response: httpx.Response = context["last_response"]
    assert response.json()["loan_id"] == loan_id


@then(parsers.parse("the response's status is {loan_status}"))
def response_status_value(context: dict[str, object], loan_status: str) -> None:
    response: httpx.Response = context["last_response"]
    assert response.json()["status"] == loan_status


@then("the response's due date is the due date the loan carried as an ACTIVE loan")
def response_due_date_matches_stored(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    loans_loan_repository,
) -> None:
    response: httpx.Response = context["last_response"]
    body = response.json()
    loan_id = body["loan_id"]
    loan = loop.run_until_complete(loans_loan_repository.find_by_id(loan_id))
    assert loan is not None, f"expected loan {loan_id}"
    assert loan.due_date is not None, "expected the returned loan to carry its due date"
    assert (
        body["due_date"] == loan.due_date.isoformat()
    ), f"expected due date {loan.due_date.isoformat()}, got {body['due_date']!r}"


@then("the response contains exactly the fields loan_id, user_id, isbn, status and due_date")
def response_exactly_five_fields(context: dict[str, object]) -> None:
    response: httpx.Response = context["last_response"]
    assert set(response.json().keys()) == LOAN_RESPONSE_FIELDS


@then(parsers.re(r'the loan with id "?(?P<loan_id>[^",]+)"? has status RETURNED'))
def loan_has_status_returned(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    loan_id: str,
    loans_loan_repository,
) -> None:
    loan = loop.run_until_complete(loans_loan_repository.find_by_id(loan_id))
    assert loan is not None, f"expected loan {loan_id}"
    assert loan.status is LoanStatus.RETURNED, f"expected RETURNED, got {loan.status.value}"


@then(
    parsers.re(
        r'a BookReturned event for the loan "?(?P<loan_id>[^",]+)"? '
        r'with isbn "?(?P<isbn>[^",]+)"? is published'
    )
)
def book_returned_event_published(
    context: dict[str, object], loan_id: str, isbn: str, loan_events
) -> None:
    events = loan_events.book_returned_events(loan_id)
    assert any(
        event["isbn"] == isbn for event in events
    ), f"no BookReturned event for {loan_id} with isbn {isbn}: {events}"


@then(parsers.re(r'the loan with id "?(?P<loan_id>[^",]+)"? still has status (?P<status>\w+)'))
def loan_still_has_status(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    loan_id: str,
    status: str,
    loans_loan_repository,
) -> None:
    loan = loop.run_until_complete(loans_loan_repository.find_by_id(loan_id))
    assert loan is not None, f"expected loan {loan_id}"
    assert loan.status is LoanStatus[status], f"expected {status}, got {loan.status.value}"


@then(parsers.re(r'no BookReturned event for the loan "?(?P<loan_id>[^",]+)"? is published'))
def no_book_returned_event_for_loan(context: dict[str, object], loan_id: str, loan_events) -> None:
    assert (
        loan_events.book_returned_events(loan_id) == []
    ), f"unexpected BookReturned events for {loan_id}: {loan_events.events}"


@then("no BookReturned event is published")
def no_book_returned_event_at_all(context: dict[str, object], loan_events) -> None:
    assert (
        loan_events.book_returned_events() == []
    ), f"unexpected BookReturned events: {loan_events.events}"
