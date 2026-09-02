"""Step definitions for features/borrow_book.feature (LOAN-1).

Borrow requests drive the production loan service app (``create_app``)
through HTTP on POST /loans; reservation results drive the production
:class:`ReservationResult` handler exposed on ``app.state`` — the same
entry point a broker consumer calls. State assertions go through the
``LoanRepository`` and ``EventPublisher`` ports.

The app is built lazily per scenario (``_client``) because the
``the due date term is N days`` step may change the global due-date term
before any request is made.

pytest-bdd has no async support: steps are synchronous and run their
async work on the shared function-scoped ``loop`` fixture. IDs, emails
and ISBNs appear quoted in plain scenarios and unquoted in scenario
outlines, so the step patterns use optional-quote regexes
(``parsers.re``).
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import httpx
from pytest_bdd import given, parsers, scenarios, then, when

from loans.domain.loan import Loan, LoanStatus
from loans.domain.user import User
from loans.infrastructure.api.main import create_app as create_loan_app

scenarios("borrow_book.feature")


def _client(
    context: dict[str, object],
    loop: asyncio.AbstractEventLoop,
    loans_repository,
    loans_loan_repository,
    loan_events,
) -> httpx.AsyncClient:
    """Lazily build the production app + ASGI client for this scenario."""
    if "client" not in context:
        term = int(context.get("due_date_term", 28))
        app = create_loan_app(
            loans_repository, loans_loan_repository, loan_events, due_date_term_days=term
        )
        context["app"] = app
        context["client"] = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://loans.test"
        )
    return context["client"]


def _post_loan(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    body: dict[str, object],
    loans_repository,
    loans_loan_repository,
    loan_events,
) -> None:
    """POST /loans and record the response in ``context``."""
    client = _client(context, loop, loans_repository, loans_loan_repository, loan_events)
    context.setdefault("responses", []).append(
        loop.run_until_complete(client.post("/loans", json=body))
    )
    context["last_response"] = context["responses"][-1]


def _deliver_result(
    loop: asyncio.AbstractEventLoop, context: dict[str, object], loan_id: str, result: str
) -> None:
    """Deliver a reservation result through the production handler."""
    app = context["app"]
    handler = app.state.reservation_result
    assert handler is not None, "loan app is not wired with a ReservationResult handler"
    window_start = datetime.now(timezone.utc)
    processed = loop.run_until_complete(handler(loan_id, result))
    window_end = datetime.now(timezone.utc)
    context["processed_loan"] = processed
    context["processed_window"] = (window_start, window_end)
    context["last_loan_id"] = loan_id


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
def user_exists(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    user_id: str,
    email: str,
    loans_repository,
) -> None:
    loop.run_until_complete(loans_repository.save(User(user_id=user_id, name=user_id, email=email)))


@given(parsers.parse("the due date term is {term} days"), converters={"term": int})
def due_date_term(context: dict[str, object], term: int) -> None:
    """Configure the global due-date term before the app is built."""
    context["due_date_term"] = term


@given(
    parsers.re(
        r'the loan for the user "?(?P<user_id>[^"]+)"? '
        r'and book "?(?P<isbn>[^"]+)"? has status ACTIVE'
    )
)
def loan_starts_active(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    user_id: str,
    isbn: str,
    loans_loan_repository,
) -> None:
    """Seed an already-active loan for the user/book pair."""
    loan = Loan(
        loan_id="seed-active-loan",
        user_id=user_id,
        isbn=isbn,
        status=LoanStatus.ACTIVE,
        due_date=datetime.now(timezone.utc) + timedelta(days=28),
    )
    loop.run_until_complete(loans_loan_repository.save(loan))


@when(
    parsers.re(
        r'a book "?(?P<isbn>[^"]*)"?\s+is borrowed on behalf of the user '
        r'"?(?P<user_id>[^"]*)"?\s*$'
    )
)
def borrow_book(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    isbn: str,
    user_id: str,
    loans_repository,
    loans_loan_repository,
    loan_events,
) -> None:
    _post_loan(
        loop,
        context,
        {"user_id": user_id, "isbn": isbn},
        loans_repository,
        loans_loan_repository,
        loan_events,
    )


@when(parsers.parse('a book "{isbn}" is borrowed without a user_id'))
def borrow_without_user_id(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    isbn: str,
    loans_repository,
    loans_loan_repository,
    loan_events,
) -> None:
    _post_loan(
        loop,
        context,
        {"isbn": isbn},
        loans_repository,
        loans_loan_repository,
        loan_events,
    )


@when(parsers.parse('a book is borrowed on behalf of the user "{user_id}" without an isbn'))
def borrow_without_isbn(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    user_id: str,
    loans_repository,
    loans_loan_repository,
    loan_events,
) -> None:
    _post_loan(
        loop,
        context,
        {"user_id": user_id},
        loans_repository,
        loans_loan_repository,
        loan_events,
    )


@when(parsers.parse("a reservation result {result} arrives for the loan"))
def reservation_result_for_last_loan(
    loop: asyncio.AbstractEventLoop, context: dict[str, object], result: str
) -> None:
    """Deliver the result for the loan named by the last borrow response."""
    response: httpx.Response = context["last_response"]
    loan_id = response.json()["loan_id"]
    _deliver_result(loop, context, loan_id, result)


@when(
    parsers.re(
        r"a reservation result (?P<result>ACTIVE|REJECTED) "
        r'arrives for the loan "?(?P<loan_id>[^"]+)"?'
    )
)
def reservation_result_for_named_loan(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    result: str,
    loan_id: str,
    loans_repository,
    loans_loan_repository,
    loan_events,
) -> None:
    _client(context, loop, loans_repository, loans_loan_repository, loan_events)
    _deliver_result(loop, context, loan_id, result)


@then(parsers.parse("the response has status {status}"), converters={"status": int})
def response_has_status(context: dict[str, object], status: int) -> None:
    response: httpx.Response = context["last_response"]
    assert response.status_code == status, (
        f"expected {status}, got {response.status_code}: {response.text}"
    )


@then(parsers.parse("the response's user_id is {user_id}"))
def response_user_id(context: dict[str, object], user_id: str) -> None:
    response: httpx.Response = context["last_response"]
    assert response.json()["user_id"] == user_id


@then(parsers.parse("the response's isbn is {isbn}"))
def response_isbn(context: dict[str, object], isbn: str) -> None:
    response: httpx.Response = context["last_response"]
    assert response.json()["isbn"] == isbn


@then(parsers.parse("the response's status is {loan_status}"))
def response_status_value(context: dict[str, object], loan_status: str) -> None:
    response: httpx.Response = context["last_response"]
    assert response.json()["status"] == loan_status


@then("the response's loan_id is a non-empty identifier")
def response_loan_id_nonempty(context: dict[str, object]) -> None:
    response: httpx.Response = context["last_response"]
    loan_id = response.json()["loan_id"]
    assert isinstance(loan_id, str) and loan_id, f"loan_id missing or empty: {response.text}"


@then("the response contains exactly the fields loan_id, user_id, isbn and status")
def response_exactly_four_fields(context: dict[str, object]) -> None:
    response: httpx.Response = context["last_response"]
    assert set(response.json().keys()) == {"loan_id", "user_id", "isbn", "status"}


@then(
    parsers.re(
        r'the loan service contains a loan for the user "?(?P<user_id>[^"]+)"? '
        r'and book "?(?P<isbn>[^"]+)"? with status (?P<status>PENDING|ACTIVE|REJECTED)'
    )
)
def loan_in_service_with_status(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    user_id: str,
    isbn: str,
    status: str,
    loans_loan_repository,
) -> None:
    loans = loop.run_until_complete(loans_loan_repository.find_for_user(user_id, isbn))
    assert any(loan.status == LoanStatus[status] for loan in loans), (
        f"expected a {status} loan for {user_id}/{isbn}, "
        f"got {[loan.status.value for loan in loans]}"
    )


@then(
    parsers.re(
        r"a loan request event for the response's loan_id is published "
        r'with the user "?(?P<user_id>[^",]+)"? and book "?(?P<isbn>[^",]+)"?'
    )
)
def loan_request_event_published(
    context: dict[str, object], user_id: str, isbn: str, loan_events
) -> None:
    response: httpx.Response = context["last_response"]
    loan_id = response.json()["loan_id"]
    events = loan_events.loan_request_events(loan_id)
    assert any(event["user_id"] == user_id and event["isbn"] == isbn for event in events), (
        f"no loan request event for {loan_id} ({user_id}, {isbn}): {events}"
    )


@then(
    parsers.re(
        r'the loan for the user "?(?P<user_id>[^"]+)"? '
        r'and book "?(?P<isbn>[^"]+)"? has status (?P<status>ACTIVE|REJECTED)'
    )
)
def loan_has_status(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    user_id: str,
    isbn: str,
    status: str,
    loans_loan_repository,
) -> None:
    loans = loop.run_until_complete(loans_loan_repository.find_for_user(user_id, isbn))
    assert any(loan.status == LoanStatus[status] for loan in loans), (
        f"expected a {status} loan for {user_id}/{isbn}, "
        f"got {[loan.status.value for loan in loans]}"
    )


@then(
    parsers.parse("the loan's due date is {term} days after the result was processed"),
    converters={"term": int},
)
def due_date_is_term_days_after_processing(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    term: int,
    loans_loan_repository,
) -> None:
    window_start, window_end = context["processed_window"]
    loan = loop.run_until_complete(loans_loan_repository.find_by_id(str(context["last_loan_id"])))
    assert loan is not None, f"expected loan {context['last_loan_id']}"
    assert loan.due_date is not None, "expected an ACTIVE loan to carry a due date"
    earliest = window_start + timedelta(days=term)
    latest = window_end + timedelta(days=term) + timedelta(seconds=1)
    assert earliest <= loan.due_date <= latest, (
        f"due date {loan.due_date} not within [{earliest}, {latest}] ({term} days after processing)"
    )


@then("the loan has no due date")
def loan_has_no_due_date(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    loans_loan_repository,
) -> None:
    loan = loop.run_until_complete(loans_loan_repository.find_by_id(str(context["last_loan_id"])))
    assert loan is not None, f"expected loan {context['last_loan_id']}"
    assert loan.due_date is None, f"expected no due date, got {loan.due_date}"


@then(
    parsers.re(
        r'the loan service still contains the loan for the user "?(?P<user_id>[^"]+)"? '
        r'and book "?(?P<isbn>[^"]+)"?'
    )
)
def loan_still_contains(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    user_id: str,
    isbn: str,
    loans_loan_repository,
) -> None:
    loans = loop.run_until_complete(loans_loan_repository.find_for_user(user_id, isbn))
    assert loans, f"expected the loan for {user_id}/{isbn} to still exist"


@then("both responses have status 202")
def both_responses_202(context: dict[str, object]) -> None:
    responses: list[httpx.Response] = context["responses"]
    for response in responses:
        assert response.status_code == 202, (
            f"expected 202, got {response.status_code}: {response.text}"
        )


@then("the loan id of the first response differs from the loan id of the second response")
def loan_ids_differ(context: dict[str, object]) -> None:
    responses: list[httpx.Response] = context["responses"]
    assert responses[0].json()["loan_id"] != responses[1].json()["loan_id"]


@then(
    parsers.re(
        r'the loan service contains exactly two loans for the user "?(?P<user_id>[^"]+)"? '
        r'and book "?(?P<isbn>[^"]+)"?'
    )
)
def exactly_two_loans_for_user_and_book(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    user_id: str,
    isbn: str,
    loans_loan_repository,
) -> None:
    loans = loop.run_until_complete(loans_loan_repository.find_for_user(user_id, isbn))
    assert len(loans) == 2, f"expected exactly 2 loans for {user_id}/{isbn}, got {len(loans)}"


@then("the loan service contains no loans")
def no_loans(context: dict[str, object], loop: asyncio.AbstractEventLoop, loans_loan_repository):
    assert loop.run_until_complete(loans_loan_repository.count()) == 0
