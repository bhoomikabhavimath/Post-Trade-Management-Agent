
import sqlite3
from uuid import uuid4

import pytest

from app.domain.enums import (
    ExceptionType,
    ExceptionPriority,
    ExecutionStatus,
    InvestigationStatus,
)
from app.domain.models import ExceptionRecord
from app.harness.coordinator import (
    InvestigationCoordinator,
    WorkflowExecutionError,
)
from app.infrastructure.repositories.run_repository import (
    SQLiteRunRepository,
)
from app.infrastructure.repositories.trade_repository import (
    InMemoryTradeRepository,
)


def make_exception() -> ExceptionRecord:
    return ExceptionRecord(
        trade_id="TRD001",
        category=ExceptionType.SETTLEMENT_INSTRUCTION_MISMATCH,
        priority=ExceptionPriority.HIGH,
        description="Settlement date mismatch detected",
    )


def test_run_lifecycle_and_identifiers_are_persisted(tmp_path):
    database_path = str(tmp_path / "ptm_test.db")
    correlation_id = uuid4()

    coordinator = InvestigationCoordinator(
        database_path=database_path,
    )

    try:
        execution = coordinator.execute(
            make_exception(),
            correlation_id=correlation_id,
        )

        run = execution["run"]
        state = execution["state"]

        assert run.status == ExecutionStatus.INVESTIGATION_REQUIRED
        assert run.correlation_id == correlation_id

        assert state["run_id"] == str(run.run_id)
        assert state["correlation_id"] == str(correlation_id)

        assert (
            state["status"]
            == InvestigationStatus.INVESTIGATION_REQUIRED
        )

        # Verify that run metadata survives repository recreation.
        persisted = SQLiteRunRepository(
            database_path
        ).get(run.run_id)

        assert persisted is not None
        assert persisted.status == ExecutionStatus.INVESTIGATION_REQUIRED

        # Verify that LangGraph checkpoint tables were created.
        with sqlite3.connect(database_path) as connection:
            tables = {
                row[0]
                for row in connection.execute(
                    """
                    SELECT name
                    FROM sqlite_master
                    WHERE type = 'table'
                    """
                )
            }

        assert "agent_runs" in tables
        assert "checkpoints" in tables
        assert "writes" in tables

    finally:
        coordinator.close()


def test_missing_business_data_maps_to_waiting_for_data(tmp_path):
    database_path = str(tmp_path / "ptm_missing.db")

    coordinator = InvestigationCoordinator(
        database_path=database_path,
    )

    exception = make_exception().model_copy(
        update={"trade_id": "NO_SUCH_TRADE"}
    )

    try:
        execution = coordinator.execute(exception)

        assert (
            execution["run"].status
            == ExecutionStatus.WAITING_FOR_DATA
        )

        assert (
            execution["state"]["status"]
            == InvestigationStatus.MISSING_DATA
        )

    finally:
        coordinator.close()


class FailOnceRepository(InMemoryTradeRepository):
    """
    Simulates a temporary infrastructure failure.
    The next repository call succeeds.
    """

    def __init__(self):
        super().__init__()
        self.fail = True

    def get_trade(self, trade_id: str):
        if self.fail:
            self.fail = False
            raise RuntimeError("Temporary repository outage")

        return super().get_trade(trade_id)


def test_failed_graph_run_can_resume_from_checkpoint(tmp_path):
    database_path = str(tmp_path / "ptm_resume.db")

    repository = FailOnceRepository()

    first_coordinator = InvestigationCoordinator(
        database_path=database_path,
        trade_repository=repository,
    )

    # First execution should fail at retrieval.
    with pytest.raises(WorkflowExecutionError) as error:
        first_coordinator.execute(make_exception())

    run_id = error.value.run_id

    assert error.value.failed_node == "retrieve_records"

    failed_run = first_coordinator.get_run(run_id)

    assert failed_run is not None
    assert failed_run.status == ExecutionStatus.FAILED
    assert failed_run.failed_node == "retrieve_records"

    first_coordinator.close()

    # Simulate an application restart.
    restarted_coordinator = InvestigationCoordinator(
        database_path=database_path,
        trade_repository=repository,
    )

    try:
        resumed = restarted_coordinator.resume(run_id)

        assert (
            resumed["run"].status
            == ExecutionStatus.INVESTIGATION_REQUIRED
        )

        assert (
            resumed["state"]["status"]
            == InvestigationStatus.INVESTIGATION_REQUIRED
        )

    finally:
        restarted_coordinator.close()


def test_unknown_run_cannot_be_resumed(tmp_path):
    coordinator = InvestigationCoordinator(
        database_path=str(tmp_path / "unknown.db"),
    )

    try:
        with pytest.raises(KeyError):
            coordinator.resume(uuid4())

    finally:
        coordinator.close()
