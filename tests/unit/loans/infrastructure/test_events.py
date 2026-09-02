"""Unit tests for the InMemoryEventPublisher adapter (LOAN-1)."""

from __future__ import annotations

import pytest

from loans.infrastructure.events import InMemoryEventPublisher


class TestInMemoryEventPublisher:
    @pytest.mark.asyncio
    async def test_publish_records_the_event(self) -> None:
        publisher = InMemoryEventPublisher()
        await publisher.publish_loan_request("loan-1", "user-1", "978-3")
        assert publisher.events == [
            {"type": "loan_request", "loan_id": "loan-1", "user_id": "user-1", "isbn": "978-3"}
        ]

    @pytest.mark.asyncio
    async def test_filter_by_loan_id(self) -> None:
        publisher = InMemoryEventPublisher()
        await publisher.publish_loan_request("loan-1", "user-1", "978-3")
        await publisher.publish_loan_request("loan-2", "user-2", "978-4")

        assert [e["loan_id"] for e in publisher.loan_request_events()] == ["loan-1", "loan-2"]
        assert publisher.loan_request_events("loan-2") == [
            {"type": "loan_request", "loan_id": "loan-2", "user_id": "user-2", "isbn": "978-4"}
        ]
        assert publisher.loan_request_events("missing") == []


class TestInMemoryEventPublisherBookReturned:
    @pytest.mark.asyncio
    async def test_publish_book_returned_records_the_event(self) -> None:
        publisher = InMemoryEventPublisher()
        await publisher.publish_book_returned("loan-1", "978-3")
        assert publisher.events == [{"type": "book_returned", "loan_id": "loan-1", "isbn": "978-3"}]

    @pytest.mark.asyncio
    async def test_book_returned_events_filter_by_loan_id(self) -> None:
        publisher = InMemoryEventPublisher()
        await publisher.publish_book_returned("loan-1", "978-3")
        await publisher.publish_book_returned("loan-2", "978-4")

        assert [e["loan_id"] for e in publisher.book_returned_events()] == ["loan-1", "loan-2"]
        assert publisher.book_returned_events("loan-2") == [
            {"type": "book_returned", "loan_id": "loan-2", "isbn": "978-4"}
        ]
        assert publisher.book_returned_events("missing") == []

    @pytest.mark.asyncio
    async def test_book_returned_events_do_not_match_other_event_types(self) -> None:
        publisher = InMemoryEventPublisher()
        await publisher.publish_loan_request("loan-1", "user-1", "978-3")

        assert publisher.book_returned_events("loan-1") == []
