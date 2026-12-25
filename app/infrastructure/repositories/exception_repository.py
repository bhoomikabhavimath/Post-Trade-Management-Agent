import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from app.domain.models import ExceptionRecord

class SQLiteExceptionRepository:
    """
    Persists automatically detected business exceptions.

    The fingerprint provides idempotency for repeated detection
    of unchanged evidence.
    """

    def __init__(self, database_path: str):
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

    def _initialize(self):

        with self._connection() as connection:

            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS detected_exceptions (
                    exception_id TEXT PRIMARY KEY,
                    trade_id TEXT NOT NULL,
                    category TEXT NOT NULL,
                    priority TEXT NOT NULL,
                    description TEXT NOT NULL,
                    fingerprint TEXT NOT NULL UNIQUE,
                    exception_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )

            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS
                ix_detected_exceptions_trade_id
                ON detected_exceptions(trade_id)
                """
            )

    def save_many(
        self,
        exceptions: list[ExceptionRecord],
    ) -> list[ExceptionRecord]:

        persisted = []

        with self._connection() as connection:

            for exception in exceptions:

                connection.execute(
                    """
                    INSERT OR IGNORE INTO detected_exceptions (
                        exception_id,
                        trade_id,
                        category,
                        priority,
                        description,
                        fingerprint,
                        exception_json,
                        created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(exception.exception_id),
                        exception.trade_id,
                        exception.category.value,
                        exception.priority.value,
                        exception.description,
                        exception.fingerprint,
                        exception.model_dump_json(),
                        datetime.now(timezone.utc).isoformat(),
                    ),
                )

                row = connection.execute(
                    """
                    SELECT exception_json
                    FROM detected_exceptions
                    WHERE fingerprint = ?
                    """,
                    (exception.fingerprint,),
                ).fetchone()

                if row is not None:
                    persisted.append(
                        ExceptionRecord.model_validate_json(
                            row["exception_json"]
                        )
                    )

        return persisted

    def get_by_trade(
        self,
        trade_id: str,
    ) -> list[ExceptionRecord]:

        with self._connection() as connection:

            rows = connection.execute(
                """
                SELECT exception_json
                FROM detected_exceptions
                WHERE trade_id = ?
                ORDER BY created_at
                """,
                (trade_id,),
            ).fetchall()

        return [
            ExceptionRecord.model_validate_json(
                row["exception_json"]
            )
            for row in rows
        ]