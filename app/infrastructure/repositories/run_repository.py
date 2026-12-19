
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator
from uuid import UUID

from app.domain.models import AgentRun


class SQLiteRunRepository:
    """
    Persists execution metadata independently of LangGraph checkpoints.
    """

    def __init__(self, database_path: str) -> None:
        self.database_path = str(database_path)

        Path(self.database_path).parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self._initialize()

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(
            self.database_path,
            timeout=30,
        )

        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 30000")

        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS agent_runs (
                    run_id TEXT PRIMARY KEY,
                    correlation_id TEXT NOT NULL,
                    exception_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    started_at TEXT,
                    updated_at TEXT NOT NULL,
                    completed_at TEXT,
                    error_message TEXT,
                    failed_node TEXT
                )
                """
            )

            # Migrate databases created before failed_node existed.
            columns = {
                row[1]
                for row in connection.execute(
                    "PRAGMA table_info(agent_runs)"
                )
            }

            if "failed_node" not in columns:
                connection.execute(
                    "ALTER TABLE agent_runs ADD COLUMN failed_node TEXT"
                )

            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS ix_agent_runs_correlation_id
                ON agent_runs(correlation_id)
                """
            )

    @staticmethod
    def _serialize(run: AgentRun) -> tuple:
        return (
            str(run.run_id),
            str(run.correlation_id),
            str(run.exception_id),
            run.status.value,
            run.created_at.isoformat(),
            run.started_at.isoformat() if run.started_at else None,
            run.updated_at.isoformat(),
            run.completed_at.isoformat() if run.completed_at else None,
            run.error_message,
            run.failed_node,
        )

    def create(self, run: AgentRun) -> AgentRun:
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO agent_runs (
                    run_id,
                    correlation_id,
                    exception_id,
                    status,
                    created_at,
                    started_at,
                    updated_at,
                    completed_at,
                    error_message,
                    failed_node
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                self._serialize(run),
            )

        return run

    def save(self, run: AgentRun) -> AgentRun:
        values = self._serialize(run)

        with self._connection() as connection:
            cursor = connection.execute(
                """
                UPDATE agent_runs
                SET
                    correlation_id = ?,
                    exception_id = ?,
                    status = ?,
                    created_at = ?,
                    started_at = ?,
                    updated_at = ?,
                    completed_at = ?,
                    error_message = ?,
                    failed_node = ?
                WHERE run_id = ?
                """,
                values[1:] + (values[0],),
            )

            if cursor.rowcount != 1:
                raise KeyError(f"Run not found: {run.run_id}")

        return run

    def get(self, run_id: UUID | str) -> AgentRun | None:
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT *
                FROM agent_runs
                WHERE run_id = ?
                """,
                (str(run_id),),
            ).fetchone()

        if row is None:
            return None

        return AgentRun.model_validate(dict(row))
