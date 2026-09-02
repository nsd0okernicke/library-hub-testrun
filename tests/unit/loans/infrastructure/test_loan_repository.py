"""Unit tests for the SQLAlchemy LoanRepository adapter (LOAN-1).

Runs against in-memory SQLite so the unit suite stays container-free;
the acceptance suite exercises the same adapter against real PostgreSQL.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine

from loans.domain.loan import Loan, LoanStatus
from loans.infrastructure.db.loan_repository import SqlAlchemyLoanRepository
from loans.infrastructure.db.models import Base


@pytest_asyncio.fixture()
async def repo() -> SqlAlchemyLoanRepository:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield SqlAlchemyLoanRepository(engine)
    await engine.dispose()


def make_loan(loan_id: str = "loan-1") -> Loan:
    return Loan(loan_id=loan_id, user_id="user-1", isbn="978-3")


class TestSqlAlchemyLoanRepository:
    @pytest.mark.asyncio
    async def test_save_then_find_by_id(self, repo: SqlAlchemyLoanRepository) -> None:
        await repo.save(make_loan())
        found = await repo.find_by_id("loan-1")
        assert found is not None and found.status == LoanStatus.PENDING

    @pytest.mark.asyncio
    async def test_find_by_id_missing_returns_none(self, repo: SqlAlchemyLoanRepository) -> None:
        assert await repo.find_by_id("missing") is None

    @pytest.mark.asyncio
    async def test_find_for_user_filters_and_sorts_by_loan_id(
        self, repo: SqlAlchemyLoanRepository
    ) -> None:
        await repo.save(make_loan("loan-b"))
        await repo.save(make_loan("loan-a"))
        await repo.save(Loan(loan_id="loan-c", user_id="user-2", isbn="978-3"))

        found = await repo.find_for_user("user-1", "978-3")

        assert [loan.loan_id for loan in found] == ["loan-a", "loan-b"]

    @pytest.mark.asyncio
    async def test_created_at_defaults_to_insert_time_and_survives_round_trip(
        self, repo: SqlAlchemyLoanRepository
    ) -> None:
        await repo.save(make_loan())
        found = await repo.find_by_id("loan-1")
        assert found is not None
        assert found.created_at is not None

    @pytest.mark.asyncio
    async def test_explicit_created_at_is_persisted(self, repo: SqlAlchemyLoanRepository) -> None:
        ts = datetime(2026, 1, 1, 9, 0, tzinfo=timezone.utc)
        await repo.save(make_loan("loan-2"))
        await repo.save(Loan(loan_id="loan-3", user_id="user-1", isbn="978-3", created_at=ts))

        found = await repo.find_by_id("loan-3")
        assert found is not None
        assert found.created_at is not None
        assert found.created_at.replace(tzinfo=timezone.utc) == ts

    @pytest.mark.asyncio
    async def test_upsert_keeps_original_created_at(self, repo: SqlAlchemyLoanRepository) -> None:
        original = make_loan()
        original.created_at = datetime(2026, 1, 1, 9, 0, tzinfo=timezone.utc)
        await repo.save(original)
        original.status = LoanStatus.REJECTED
        original.created_at = datetime(2026, 2, 2, tzinfo=timezone.utc)
        await repo.save(original)

        found = await repo.find_by_id("loan-1")
        assert found is not None
        assert found.created_at is not None
        assert found.created_at.replace(tzinfo=None) == datetime(2026, 1, 1, 9, 0)

    @pytest.mark.asyncio
    async def test_list_for_user_orders_newest_first_with_loan_id_tiebreak(
        self, repo: SqlAlchemyLoanRepository
    ) -> None:
        base = datetime(2026, 1, 1, 9, 0, tzinfo=timezone.utc)
        await repo.save(Loan(loan_id="loan-a", user_id="user-1", isbn="978-3", created_at=base))
        await repo.save(Loan(loan_id="loan-b", user_id="user-1", isbn="978-3", created_at=base))
        await repo.save(Loan(loan_id="loan-c", user_id="user-1", isbn="978-3", created_at=base))
        await repo.save(Loan(loan_id="loan-d", user_id="user-2", isbn="978-3"))

        entries, total = await repo.list_for_user("user-1", page=1, page_size=20)

        assert [loan.loan_id for loan in entries] == ["loan-a", "loan-b", "loan-c"]
        assert total == 3

    @pytest.mark.asyncio
    async def test_list_for_user_pages_and_reports_total(
        self, repo: SqlAlchemyLoanRepository
    ) -> None:
        base = datetime(2026, 1, 1, 9, 0, tzinfo=timezone.utc)
        for index, loan_id in enumerate(("loan-1", "loan-2", "loan-3")):
            await repo.save(
                Loan(
                    loan_id=loan_id,
                    user_id="user-1",
                    isbn="978-3",
                    created_at=base + timedelta(hours=index),
                )
            )

        page_1, total = await repo.list_for_user("user-1", page=1, page_size=2)
        page_2, total_2 = await repo.list_for_user("user-1", page=2, page_size=2)
        page_3, total_3 = await repo.list_for_user("user-1", page=3, page_size=2)

        assert [loan.loan_id for loan in page_1] == ["loan-3", "loan-2"]
        assert [loan.loan_id for loan in page_2] == ["loan-1"]
        assert page_3 == []
        assert total == total_2 == total_3 == 3

    @pytest.mark.asyncio
    async def test_count(self, repo: SqlAlchemyLoanRepository) -> None:
        await repo.save(make_loan("loan-a"))
        await repo.save(make_loan("loan-b"))
        assert await repo.count() == 2

    @pytest.mark.asyncio
    async def test_save_upserts_status_and_due_date(self, repo: SqlAlchemyLoanRepository) -> None:
        loan = make_loan()
        await repo.save(loan)
        due = datetime(2026, 9, 30, 12, 0, tzinfo=timezone.utc)
        loan.activate(due)
        await repo.save(loan)

        found = await repo.find_by_id("loan-1")
        assert found is not None
        assert found.status == LoanStatus.ACTIVE
        # SQLite drops the tzinfo on round-trip; compare the wall clock.
        assert found.due_date is not None
        assert found.due_date.replace(tzinfo=timezone.utc) == due

    @pytest.mark.asyncio
    async def test_reject_stores_null_due_date(self, repo: SqlAlchemyLoanRepository) -> None:
        loan = make_loan()
        loan.activate(datetime(2026, 9, 30, tzinfo=timezone.utc))
        loan.reject()
        await repo.save(loan)

        found = await repo.find_by_id("loan-1")
        assert found is not None and found.status == LoanStatus.REJECTED
        assert found.due_date is None


class TestSqlAlchemyLoanRepositoryOverdue:
    NOW = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)

    async def _save_active(self, repo, loan_id: str, due_date: datetime, user_id: str) -> None:
        await repo.save(
            Loan(
                loan_id=loan_id,
                user_id=user_id,
                isbn="978-3",
                status=LoanStatus.ACTIVE,
                due_date=due_date,
            )
        )

    @pytest.mark.asyncio
    async def test_list_overdue_returns_only_active_past_due_loans(
        self, repo: SqlAlchemyLoanRepository
    ) -> None:
        await self._save_active(repo, "loan-1", self.NOW - timedelta(days=3), "user-1")
        await self._save_active(repo, "loan-2", self.NOW - timedelta(days=1), "user-2")
        await self._save_active(repo, "loan-3", self.NOW + timedelta(days=5), "user-1")
        await repo.save(
            Loan(
                loan_id="loan-4",
                user_id="user-1",
                isbn="978-3",
                status=LoanStatus.RETURNED,
                due_date=self.NOW - timedelta(days=2),
            )
        )

        entries, total = await repo.list_overdue(self.NOW, page=1, page_size=20)

        assert [loan.loan_id for loan in entries] == ["loan-1", "loan-2"]
        assert total == 2

    @pytest.mark.asyncio
    async def test_list_overdue_due_exactly_now_is_not_overdue(
        self, repo: SqlAlchemyLoanRepository
    ) -> None:
        await self._save_active(repo, "loan-1", self.NOW, "user-1")

        entries, total = await repo.list_overdue(self.NOW, page=1, page_size=20)

        assert entries == []
        assert total == 0

    @pytest.mark.asyncio
    async def test_list_overdue_orders_by_due_date_then_loan_id(
        self, repo: SqlAlchemyLoanRepository
    ) -> None:
        shared = self.NOW - timedelta(days=2)
        await self._save_active(repo, "loan-b", self.NOW - timedelta(days=1), "user-1")
        await self._save_active(repo, "loan-a", shared, "user-2")
        await self._save_active(repo, "loan-c", shared, "user-1")

        entries, _ = await repo.list_overdue(self.NOW, page=1, page_size=20)

        assert [loan.loan_id for loan in entries] == ["loan-a", "loan-c", "loan-b"]

    @pytest.mark.asyncio
    async def test_list_overdue_pages_and_reports_total(
        self, repo: SqlAlchemyLoanRepository
    ) -> None:
        for index, loan_id in enumerate(("loan-1", "loan-2", "loan-3")):
            await self._save_active(repo, loan_id, self.NOW - timedelta(days=index + 1), "user-1")

        page_1, total = await repo.list_overdue(self.NOW, page=1, page_size=2)
        page_2, _ = await repo.list_overdue(self.NOW, page=2, page_size=2)
        page_3, total_3 = await repo.list_overdue(self.NOW, page=3, page_size=2)

        assert [loan.loan_id for loan in page_1] == ["loan-3", "loan-2"]
        assert [loan.loan_id for loan in page_2] == ["loan-1"]
        assert page_3 == []
        assert total == total_3 == 3
