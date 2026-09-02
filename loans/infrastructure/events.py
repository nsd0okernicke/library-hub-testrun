"""Event publisher adapter for the loan service (LOAN-1).

MVP stand-in for a message broker: events are collected in memory so the
service's published output stays observable. Swap this adapter for a real
broker adapter without touching the use cases.
"""

from __future__ import annotations

from loans.domain.ports import EventPublisher


class InMemoryEventPublisher(EventPublisher):
    """Collects published events in an in-memory log."""

    def __init__(self) -> None:
        """Start with an empty event log."""
        self.events: list[dict[str, str]] = []

    async def publish_loan_request(self, loan_id: str, user_id: str, isbn: str) -> None:
        """Record a loan request event in the log."""
        self.events.append(
            {"type": "loan_request", "loan_id": loan_id, "user_id": user_id, "isbn": isbn}
        )

    def loan_request_events(self, loan_id: str | None = None) -> list[dict[str, str]]:
        """Return published loan request events, optionally for one loan."""
        if loan_id is None:
            return list(self.events)
        return [e for e in self.events if e["loan_id"] == loan_id]

    async def publish_book_returned(self, loan_id: str, isbn: str) -> None:
        """Record a BookReturned event in the log (LOAN-4)."""
        self.events.append({"type": "book_returned", "loan_id": loan_id, "isbn": isbn})

    def book_returned_events(self, loan_id: str | None = None) -> list[dict[str, str]]:
        """Return published BookReturned events, optionally for one loan."""
        matches = [e for e in self.events if e["type"] == "book_returned"]
        if loan_id is None:
            return matches
        return [e for e in matches if e["loan_id"] == loan_id]
