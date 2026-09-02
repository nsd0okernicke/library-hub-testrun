"""Step definitions for features/create_user.feature (LOAN-0).

Every step drives the production loan service app (``loans.infrastructure
api.main.create_app``) through HTTP and asserts state through the
``UserRepository`` port. The ``loans_client`` / ``loans_repository`` /
``loop`` fixtures come from ``conftest.py``.

pytest-bdd has no async support: steps are synchronous and run their
async work on the shared function-scoped ``loop`` fixture. Names and
emails appear quoted in plain scenarios and unquoted in scenario
outlines, so the step patterns use optional-quote regexes
(``parsers.re``). ``the creation is rejected with status`` and
``the response has status`` steps are re-registered here (step definitions
are module-scoped in pytest-bdd).
"""

from __future__ import annotations

import asyncio

import httpx
from pytest_bdd import given, parsers, scenarios, then, when

from loans.domain.user import User

scenarios("create_user.feature")


@given("the loan service is running")
def loan_service_running(context: dict[str, object], loans_client: httpx.AsyncClient) -> None:
    context["client"] = loans_client
    context["created"] = []


def _post_user(
    loop: asyncio.AbstractEventLoop, context: dict[str, object], body: dict[str, object]
) -> None:
    """POST /users and record the response in ``context``."""
    client: httpx.AsyncClient = context["client"]
    created: list[tuple[str, httpx.Response]] = context["created"]
    response = loop.run_until_complete(client.post("/users", json=body))
    context["last_response"] = response
    created.append((str(body.get("email", "")), response))


@when(
    parsers.re(
        r'a user is created with name "?(?P<name>[^",]*)"? ' r'and email "?(?P<email>[^",]+)"?'
    )
)
def create_user(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    name: str,
    email: str,
) -> None:
    _post_user(loop, context, {"name": name, "email": email})


@when(parsers.parse('a user is created with email "{email}" without a name'))
def create_user_without_name(
    loop: asyncio.AbstractEventLoop, context: dict[str, object], email: str
) -> None:
    _post_user(loop, context, {"email": email})


@when(parsers.parse('a user is created with name "{name}" without an email'))
def create_user_without_email(
    loop: asyncio.AbstractEventLoop, context: dict[str, object], name: str
) -> None:
    _post_user(loop, context, {"name": name})


@given(parsers.parse('a user with name "{name}" and email "{email}" exists in the loan service'))
def existing_user(
    loop: asyncio.AbstractEventLoop,
    name: str,
    email: str,
    loans_repository,
) -> None:
    loop.run_until_complete(
        loans_repository.save(User(user_id="existing-user", name=name, email=email))
    )


@then(parsers.parse("the creation is rejected with status {status}"), converters={"status": int})
def rejected_with_status(context: dict[str, object], status: int) -> None:
    response: httpx.Response = context["last_response"]
    assert (
        response.status_code == status
    ), f"expected {status}, got {response.status_code}: {response.text}"


@then(parsers.parse("the response has status {status}"), converters={"status": int})
def response_has_status(context: dict[str, object], status: int) -> None:
    response: httpx.Response = context["last_response"]
    assert (
        response.status_code == status
    ), f"expected {status}, got {response.status_code}: {response.text}"


@then(parsers.parse("the response's name is {name}"))
def response_name(context: dict[str, object], name: str) -> None:
    response: httpx.Response = context["last_response"]
    assert response.json()["name"] == name


@then(parsers.parse("the response's email is {email}"))
def response_email(context: dict[str, object], email: str) -> None:
    response: httpx.Response = context["last_response"]
    assert response.json()["email"] == email


@then("the response's user_id is a non-empty identifier")
def response_user_id_nonempty(context: dict[str, object]) -> None:
    response: httpx.Response = context["last_response"]
    user_id = response.json()["user_id"]
    assert isinstance(user_id, str) and user_id, f"user_id missing or empty: {response.text}"


@then("the response contains exactly the fields user_id, name and email")
def response_exactly_three_fields(context: dict[str, object]) -> None:
    response: httpx.Response = context["last_response"]
    assert set(response.json().keys()) == {"user_id", "name", "email"}


@then(
    parsers.re(
        r'the loan service contains a user with email "?(?P<email>[^",]+)"? '
        r"and the response's user id"
    )
)
def user_in_service_with_response_id(
    loop: asyncio.AbstractEventLoop,
    context: dict[str, object],
    email: str,
    loans_repository,
) -> None:
    found = loop.run_until_complete(loans_repository.find_by_email(email))
    assert found is not None, f"expected user {email} in the loan service"
    response: httpx.Response = context["last_response"]
    assert found.user_id == response.json()["user_id"]


@then("both responses have status 201")
def both_responses_201(context: dict[str, object]) -> None:
    created: list[tuple[str, httpx.Response]] = context["created"]
    for email, response in created:
        assert (
            response.status_code == 201
        ), f"expected 201 for {email}, got {response.status_code}: {response.text}"


@then(
    parsers.re(
        r'the user id of the response for "(?P<first>[^"]+)" differs from '
        r'the user id of the response for "(?P<second>[^"]+)"'
    )
)
def user_ids_differ(context: dict[str, object], first: str, second: str) -> None:
    created: dict[str, httpx.Response] = dict(context["created"])
    assert created[first].json()["user_id"] != created[second].json()["user_id"]


@then(parsers.re(r'the loan service contains exactly one user with email "?(?P<email>[^",]+)"?'))
def exactly_one_user_with_email(
    loop: asyncio.AbstractEventLoop, email: str, loans_repository
) -> None:
    found = loop.run_until_complete(loans_repository.find_by_email(email))
    assert found is not None, f"expected user {email} in the loan service"
    assert loop.run_until_complete(loans_repository.count()) == 1, "expected exactly one user"


@then(parsers.parse('the loan service contains no user with email "{email}"'))
def no_user_with_email(loop: asyncio.AbstractEventLoop, email: str, loans_repository) -> None:
    assert (
        loop.run_until_complete(loans_repository.find_by_email(email)) is None
    ), f"expected no user with email {email}"


@then(parsers.parse('the loan service contains no user with name "{name}"'))
def no_user_with_name(loop: asyncio.AbstractEventLoop, name: str, loans_repository) -> None:
    assert (
        loop.run_until_complete(loans_repository.find_by_name(name)) == []
    ), f"expected no user named {name}"
