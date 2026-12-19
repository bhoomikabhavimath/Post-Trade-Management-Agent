
import sqlite3
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver


class SQLiteCheckpointStore:
    """
    Owns the SQLite connection used by LangGraph's checkpointer.
    """

    def __init__(self, database_path: str) -> None:
        path = Path(database_path)

        path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self._connection = sqlite3.connect(
            str(path),
            check_same_thread=False,
            timeout=30,
        )

        self._connection.row_factory = sqlite3.Row

        self._connection.execute(
            "PRAGMA busy_timeout = 30000"
        )

        self._connection.execute(
            "PRAGMA journal_mode = WAL"
        )

        self.checkpointer = SqliteSaver(self._connection)

    def close(self) -> None:
        self._connection.close()
