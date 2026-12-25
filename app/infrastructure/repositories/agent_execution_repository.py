import sqlite3

from contextlib import contextmanager
from pathlib import Path

from uuid import UUID

from app.domain.models import AgentExecutionRecord


class SQLiteAgentExecutionRepository:
    """
    Persists individual agent execution attempts.

    Run-level information remains in SQLiteRunRepository.
    Agent-level information is stored here.
    """

    def __init__(self, database_path: str) -> None:
        self.database_path = str(database_path)

        Path(self.database_path).parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self._initialize()

    @contextmanager
    def _connection(self):

        connection = sqlite3.connect(
            self.database_path,
            timeout=30,
        )

        connection.row_factory = sqlite3.Row

        connection.execute(
            "PRAGMA busy_timeout = 30000"
        )

        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize(self) -> None:

        with self._connection() as connection:

            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS agent_executions (
                    execution_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    correlation_id TEXT NOT NULL,
                    exception_id TEXT NOT NULL,
                    agent_name TEXT NOT NULL,
                    attempt INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    completed_at TEXT,
                    duration_ms INTEGER,
                    error_type TEXT,
                    error_message TEXT,

                    UNIQUE(run_id, agent_name, attempt)
                )
                """
            )

            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS
                ix_agent_executions_run_id
                ON agent_executions(run_id)
                """
            )

            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS
                ix_agent_executions_correlation_id
                ON agent_executions(correlation_id)
                """
            )

    @staticmethod
    def _serialize(record: AgentExecutionRecord) -> tuple:

        return (
            str(record.execution_id),
            str(record.run_id),
            str(record.correlation_id),
            str(record.exception_id),
            record.agent_name,
            record.attempt,
            record.status.value,
            record.started_at.isoformat(),
            (
                record.completed_at.isoformat()
                if record.completed_at
                else None
            ),
            record.duration_ms,
            record.error_type,
            record.error_message,
        )

    def create(self, record: AgentExecutionRecord) -> None:

        with self._connection() as connection:

            connection.execute(
                """
                INSERT INTO agent_executions (
                    execution_id,
                    run_id,
                    correlation_id,
                    exception_id,
                    agent_name,
                    attempt,
                    status,
                    started_at,
                    completed_at,
                    duration_ms,
                    error_type,
                    error_message
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                self._serialize(record),
            )

    def save(self, record: AgentExecutionRecord) -> None:

        values = self._serialize(record)

        with self._connection() as connection:

            cursor = connection.execute(
                """
                UPDATE agent_executions
                SET
                    status = ?,
                    completed_at = ?,
                    duration_ms = ?,
                    error_type = ?,
                    error_message = ?
                WHERE execution_id = ?
                """,
                (
                    values[6],
                    values[8],
                    values[9],
                    values[10],
                    values[11],
                    values[0],
                ),
            )

            if cursor.rowcount != 1:
                raise KeyError(
                    f"Agent execution not found: "
                    f"{record.execution_id}"
                )

    def get_by_run(
        self,
        run_id: UUID | str,
    ) -> list[AgentExecutionRecord]:

        with self._connection() as connection:

            rows = connection.execute(
                """
                SELECT *
                FROM agent_executions
                WHERE run_id = ?
                ORDER BY started_at, attempt
                """,
                (str(run_id),),
            ).fetchall()

        return [
            AgentExecutionRecord.model_validate(dict(row))
            for row in rows
        ]

    def get(
        self,
        execution_id: UUID | str,
    ) -> AgentExecutionRecord | None:

        with self._connection() as connection:

            row = connection.execute(
                """
                SELECT *
                FROM agent_executions
                WHERE execution_id = ?
                """,
                (str(execution_id),),
            ).fetchone()

        if row is None:
            return None

        return AgentExecutionRecord.model_validate(dict(row))