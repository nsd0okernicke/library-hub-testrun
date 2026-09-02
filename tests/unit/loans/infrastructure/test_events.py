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
