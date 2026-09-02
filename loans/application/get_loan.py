"""GetLoan use case (LOAN-2): look up a single loan by loan id."""

from __future__ import annotations

from loans.domain.loan import Loan
from loans.domain.ports import LoanRepository


class LoanNotFound(ValueError):
    """Raised when no loan exists for the requested loan id (HTTP 404)."""


class GetLoan:
    """Look up a loan by loan id through the :class:`LoanRepository` port.

    Returns the loan's current state at the moment of the request,
    including any reservation result applied after the borrow.
    """

    def __init__(self, loan_repository: LoanRepository) -> None:
        """Bind the use case to its repository port."""
        self._loans = loan_repository

    async def __call__(self, loan_id: str) -> Loan:
        """Return the loan for ``loan_id`` or raise :class:`LoanNotFound`.

        Raises :class:`LoanNotFound` when no loan with this id exists in
        the loan service.
        """
        loan = await self._loans.find_by_id(loan_id)
        if loan is None:
            raise LoanNotFound(f"loan {loan_id} does not exist in the loan service")
        return loan
