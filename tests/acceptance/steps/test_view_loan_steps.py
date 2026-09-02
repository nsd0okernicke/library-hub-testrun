"""Step definitions for features/view_loan_by_id.feature (LOAN-2).

pytest-bdd 8 scopes step definitions per module, so this file is
self-contained: status requests drive the production loan service app
(``create_app``) through HTTP on GET /loans/{loan_id}, borrow requests
through POST /loans, and reservation results through the production
:class:`ReservationResult` handler exposed on ``app.state`` — the same
entry points a broker consumer calls.

The app is built lazily per scenario (``_client``) so the transition
scenario can drive a borrow and then a reservation result before the
status request.

pytest-bdd has no async support: steps are synchronous and run their
async work on the shared function-scoped ``loop`` fixture. Loan ids,
user ids, ISBNs and emails appear quoted in plain scenarios and
unquoted in scenario outlines, so the step patterns use optional-quote
regexes (``parsers.re``).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx
from pytest_bdd import given, parsers, scenarios, then, when

from loans.domain.loan import Loan, LoanStatus
from loans.domain.user import User
from loans.infrastructure.api.main import create_app as create_loan_app

scenarios("view_loan_by_id.feature")

LOAN_RESPONSE_FIELDS = {"loan_id", "user_id", "isbn", "status", "due_date"}


def _client(
    context: dict[str, object],
    loop,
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
    loop,
    context: dict[str, object],
    body: dict[str, object],
    loans_repository,
    loans_loan_repository,
    loan_events,
) -> None:
    """POST /loans and record the response in ``context``."""
    client = _client(context, loop, loans_repository, loans_loan_repository, loan_events)
    context["last_response"] = loop.run_until_complete(client.post("/loans", json=body))


def _get_loan(
    loop,
    context: dict[str, object],
    loan_id: str,
    loans_repository,
    loans_loan_repository,
    loan_events,
) -> None:
    """GET /loans/{loan_id} and record the response in ``context``."""
    client = _client(context, loop, loans_repository, loans_loan_repository, loan_events)
    context["last_response"] = loop.run_until_complete(client.get(f"/loans/{loan_id}"))


def _deliver_result(loop, context: dict[str, object], loan_id: str, result: str) -> None:
    """Deliver a reservation result through the production handler."""
    app = context["app"]
    handler = app.state.reservation_result
    assert handler is not None, "loan app is not wired with a ReservationResult handler"
    loop.run_until_complete(handler(loan_id, result))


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
        r'and book "?(?P<isbn>[^"]+)"? is in status (?P<status>PENDING|ACTIVE|REJECTED)'
    )
)
def seed_loan_in_status(
    loop,
    context: dict[str, object],
    loan_id: str,
    user_id: str,
    isbn: str,
    status: str,
    loans_loan_repository,
) -> None:
    """Persist a loan already in the named status (ACTIVE carries a due date)."""
    loan = Loan(loan_id=loan_id, user_id=user_id, isbn=isbn, status=LoanStatus[status])
    if status == "ACTIVE":
        loan.due_date = datetime.now(timezone.utc) + timedelta(days=28)
    loop.run_until_complete(loans_loan_repository.save(loan))


@when(
    parsers.re(
        r'a book "?(?P<isbn>[^"]*)"?\s+is borrowed on behalf of the user '
        r'"?(?P<user_id>[^"]*)"?\s*$'
    )
)
def borrow_book(
    loop,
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


@when(parsers.parse("a reservation result {result} arrives for the loan"))
def reservation_result_for_last_loan(loop, context: dict[str, object], result: str) -> None:
    """Deliver the result for the loan named by the last borrow response."""
    response: httpx.Response = context["last_response"]
    loan_id = response.json()["loan_id"]
    _deliver_result(loop, context, loan_id, result)


@when(parsers.re(r'the status of the loan "?(?P<loan_id>[^"]+)"? is requested'))
def request_loan_status(
    loop,
    context: dict[str, object],
    loan_id: str,
    loans_repository,
    loans_loan_repository,
    loan_events,
) -> None:
    """GET /loans/{loan_id} and record the response."""
    _get_loan(loop, context, loan_id, loans_repository, loans_loan_repository, loan_events)


@when("the status of the response's loan_id is requested")
def request_response_loan_status(
    loop,
    context: dict[str, object],
    loans_repository,
    loans_loan_repository,
    loan_events,
) -> None:
    """GET the loan named by the loan_id of the last response."""
    response: httpx.Response = context["last_response"]
    loan_id = response.json()["loan_id"]
    _get_loan(loop, context, loan_id, loans_repository, loans_loan_repository, loan_events)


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


@then(parsers.parse("the response's due date is {due_date}"))
def response_due_date(context: dict[str, object], due_date: str) -> None:
    """Assert the due_date field is null or a parseable ISO timestamp."""
    response: httpx.Response = context["last_response"]
    value = response.json()["due_date"]
    if due_date == "null":
        assert value is None, f"expected due_date null, got {value!r}"
    elif due_date == "a timestamp":
        assert value is not None, "expected a due-date timestamp, got null"
        datetime.fromisoformat(value)
    else:
        raise AssertionError(f"unsupported due_date expectation {due_date!r}")


@then("the response contains exactly the fields loan_id, user_id, isbn, status and due_date")
def response_exactly_five_fields(context: dict[str, object]) -> None:
    response: httpx.Response = context["last_response"]
    assert set(response.json().keys()) == LOAN_RESPONSE_FIELDS


@then("the response contains no loan fields")
def response_no_loan_fields(context: dict[str, object]) -> None:
    response: httpx.Response = context["last_response"]
    body = response.json()
    assert not (
        set(body.keys()) & LOAN_RESPONSE_FIELDS
    ), f"404 response must carry no loan fields, got {sorted(body.keys())}"
