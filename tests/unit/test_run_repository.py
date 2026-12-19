
from uuid import uuid4

from app.domain.enums import ExecutionStatus
from app.domain.models import AgentRun
from app.infrastructure.repositories.run_repository import (
    SQLiteRunRepository,
)


def test_run_repository_create_get_and_update(tmp_path):
    database_path = str(tmp_path / "runs.db")
    repository = SQLiteRunRepository(database_path)

    run = AgentRun(
        exception_id=uuid4(),
    )

    # Create
    repository.create(run)

    loaded = repository.get(run.run_id)

    assert loaded is not None
    assert loaded.run_id == run.run_id
    assert loaded.status == ExecutionStatus.CREATED

    # Update
    updated = loaded.model_copy(
        update={
            "status": ExecutionStatus.FAILED,
            "error_message": "Temporary repository failure",
            "failed_node": "retrieve_records",
        }
    )

    repository.save(updated)

    persisted = repository.get(run.run_id)

    assert persisted is not None
    assert persisted.status == ExecutionStatus.FAILED
    assert persisted.failed_node == "retrieve_records"
    assert persisted.error_message == "Temporary repository failure"


def test_run_repository_returns_none_for_unknown_run(tmp_path):
    repository = SQLiteRunRepository(
        str(tmp_path / "runs.db")
    )

    assert repository.get(uuid4()) is None
