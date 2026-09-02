"""Unit tests for the loan-service ports (LOAN-4): the ABCs must stay strict
and the port signatures must stay valid, so partial implementations and
broken annotations cannot slip through silently."""

from __future__ import annotations

import typing

from loans.domain.ports import EventPublisher, LoanRepository, UserRepository

EXPECTED_ABSTRACT = {
    LoanRepository: {
        "save",
        "find_by_id",
        "find_for_user",
        "list_for_user",
        "list_overdue",
        "count",
    },
    EventPublisher: {
        "publish_loan_request",
        "publish_book_returned",
    },
    UserRepository: {
        "save",
        "find_by_email",
        "find_by_id",
        "find_by_name",
        "count",
    },
}


def test_port_abstract_method_sets() -> None:
    """Every port must keep exactly its documented abstract methods:
    dropping one @abstractmethod would let incomplete implementations be
    instantiated without error."""
    for port, expected in EXPECTED_ABSTRACT.items():
        assert set(port.__abstractmethods__) == expected, port.__name__


def test_port_annotations_evaluate() -> None:
    """All port signature annotations must be valid type expressions."""
    for port in (LoanRepository, EventPublisher, UserRepository):
        for _name, method in vars(port).items():
            if callable(method):
                typing.get_type_hints(method)
