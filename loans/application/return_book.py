"""ReturnBook use case (LOAN-4): return a borrowed book."""

from __future__ import annotations

from loans.application.get_loan import LoanNotFound
from loans.domain.loan import Loan, LoanStatus
from loans.domain.ports import EventPublisher, LoanRepository


class LoanNotReturnable(ValueError):
    """Raised when a return request names a loan whose status is not ACTIVE
    (HTTP 409): the loan's status is unchanged and no event is published."""


class ReturnBook:
    """Returns an ACTIVE loan: transitions it to RETURNED and publishes the
    BookReturned event.

    Only a loan whose status is ACTIVE can be returned. A request for a loan
    in status PENDING, REJECTED or RETURNED raises :class:`LoanNotReturnable`
    with the status unchanged and no event; a request for an unknown loan id
    raises :class:`LoanNotFound` with no event. The due date plays no part in
    the decision: it is preserved on the returned loan.
    """

    def __init__(self, loan_repository: LoanRepository, event_publisher: EventPublisher) -> None:
        """Bind the use case to its ports."""
        self._loans = loan_repository
        self._events = event_publisher

    async def __call__(self, loan_id: str) -> Loan:
        """Return the loan with this id and return the updated loan.

        Raises :class:`LoanNotFound` for an unknown loan id and
        :class:`LoanNotReturnable` for a loan that is not ACTIVE; in both
        cases no event is published and the loan record is unchanged.
        """
        loan = await self._loans.find_by_id(loan_id)
        if loan is None:
            raise LoanNotFound(f"loan {loan_id} does not exist in the loan service")
        if loan.status is not LoanStatus.ACTIVE:
            raise LoanNotReturnable(f"loan {loan_id} is {loan.status.value}, not ACTIVE")
        loan.return_book()
        await self._loans.save(loan)
        await self._events.publish_book_returned(loan.loan_id, loan.isbn)
        return loan
