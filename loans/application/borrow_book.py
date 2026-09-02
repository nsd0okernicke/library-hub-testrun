"""BorrowBook use case (LOAN-1): accept a borrow request immediately."""

from __future__ import annotations

import uuid
from collections.abc import Callable

from loans.domain.loan import Loan
from loans.domain.ports import EventPublisher, LoanRepository, UserRepository


class InvalidBorrowInput(ValueError):
    """Raised when user_id or isbn is missing/blank (HTTP 400)."""


class UnknownUser(ValueError):
    """Raised when the user_id does not exist in the loan service (HTTP 404)."""


class BorrowBook:
    """Accepts a borrow request and returns a PENDING loan immediately.

    Validates that user_id and isbn are non-empty, that the user exists
    (the isbn is deliberately NOT validated against the catalog at request
    time), generates the loan_id, persists the PENDING loan, and publishes
    the loan request event. There is no limit on concurrent active loans
    per user.
    """

    def __init__(
        self,
        user_repository: UserRepository,
        loan_repository: LoanRepository,
        event_publisher: EventPublisher,
        loan_id_factory: Callable[[], str] | None = None,
    ) -> None:
        """Bind the use case to its ports.

        ``loan_id_factory`` may be injected for tests; by default a random
        UUID4 hex string is used.
        """
        self._users = user_repository
        self._loans = loan_repository
        self._events = event_publisher
        self._loan_id_factory = loan_id_factory or (lambda: uuid.uuid4().hex)

    async def __call__(self, user_id: str, isbn: str) -> Loan:
        """Create and persist a PENDING loan, then publish the request event.

        Raises :class:`InvalidBorrowInput` for a missing/blank user_id or
        isbn and :class:`UnknownUser` for a user that does not exist. In
        both cases no loan is persisted and no event is published.
        """
        if not user_id.strip() or not isbn.strip():
            raise InvalidBorrowInput("user_id and isbn are required and must be non-empty")

        if await self._users.find_by_id(user_id) is None:
            raise UnknownUser(f"user {user_id} does not exist in the loan service")

        loan = Loan(loan_id=self._loan_id_factory(), user_id=user_id, isbn=isbn)
        await self._loans.save(loan)
        await self._events.publish_loan_request(loan.loan_id, loan.user_id, loan.isbn)
        return loan
