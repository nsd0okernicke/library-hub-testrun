"""ReservationResult use case (LOAN-1): settle a loan request in the background."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from loans.domain.loan import Loan, LoanStatus
from loans.domain.ports import LoanRepository


class InvalidReservationResult(ValueError):
    """Raised when the result is neither ACTIVE nor REJECTED."""


DEFAULT_DUE_DATE_TERM = timedelta(days=28)


class ReservationResult:
    """Applies a reservation result event to the loan it names.

    ACTIVE transitions the loan to ACTIVE with its due date set to the
    global due-date term (default 28 days) counted from the moment the
    result is processed. REJECTED transitions it to REJECTED without a
    due date. A result naming a loan id that does not exist is ignored.
    """

    def __init__(
        self,
        loan_repository: LoanRepository,
        due_date_term: timedelta = DEFAULT_DUE_DATE_TERM,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        """Bind the handler to its port.

        ``due_date_term`` is a single global configuration of the loan
        service (not overridable per request); ``clock`` may be injected
        for tests.
        """
        self._loans = loan_repository
        self._due_date_term = due_date_term
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    async def __call__(self, loan_id: str, result: str) -> Loan | None:
        """Apply the result to the named loan.

        Returns the updated loan, or None when the loan does not exist
        (the result is ignored). Raises :class:`InvalidReservationResult`
        for an unknown result value.
        """
        loan = await self._loans.find_by_id(loan_id)
        if loan is None:
            return None
        if result == LoanStatus.ACTIVE.value:
            loan.activate(self._clock() + self._due_date_term)
        elif result == LoanStatus.REJECTED.value:
            loan.reject()
        else:
            raise InvalidReservationResult(f"unknown reservation result {result!r}")
        await self._loans.save(loan)
        return loan
