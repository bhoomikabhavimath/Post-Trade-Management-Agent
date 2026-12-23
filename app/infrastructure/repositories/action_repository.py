import sqlite3
from pathlib import Path
from contextlib import contextmanager

from app.domain.action_schemas import (
    ActionProposal,
    ApprovalRecord,
    ExecutionRecord,
    PolicyValidationResult,
)
from app.domain.enums import ActionStatus, ApprovalDecision


class SQLiteActionRepository:
    """
    Persists action proposals, policy decisions, approvals
    and execution records independently of LangGraph checkpoints.
    """

    def __init__(self, database_path: str):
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
        connection.execute("PRAGMA busy_timeout = 30000")
        connection.execute("PRAGMA foreign_keys = ON")

        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize(self):
        with self._connection() as connection:

            connection.execute("""
                CREATE TABLE IF NOT EXISTS action_records (
                    action_id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    proposal_json TEXT NOT NULL,
                    validation_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS approval_records (
                    action_id TEXT PRIMARY KEY,
                    approval_json TEXT NOT NULL,
                    FOREIGN KEY(action_id)
                        REFERENCES action_records(action_id)
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS execution_records (
                    execution_id TEXT PRIMARY KEY,
                    action_id TEXT NOT NULL,
                    idempotency_key TEXT NOT NULL UNIQUE,
                    status TEXT NOT NULL,
                    execution_json TEXT NOT NULL,
                    FOREIGN KEY(action_id)
                        REFERENCES action_records(action_id)
                )
            """)

    def save_action(
        self,
        proposal: ActionProposal,
        validation: PolicyValidationResult,
    ) -> None:
        """
        Saves an action proposal and its policy validation result.

        If the action already exists, its proposal and validation
        information are updated.
        """

        with self._connection() as connection:

            connection.execute(
                """
                INSERT INTO action_records (
                    action_id,
                    run_id,
                    status,
                    proposal_json,
                    validation_json,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?)

                ON CONFLICT(action_id) DO UPDATE SET
                    status = excluded.status,
                    proposal_json = excluded.proposal_json,
                    validation_json = excluded.validation_json
                """,
                (
                    str(proposal.action_id),
                    proposal.run_id,
                    proposal.status.value,
                    proposal.model_dump_json(),
                    validation.model_dump_json(),
                    proposal.created_at.isoformat(),
                ),
            )

    def get_action(self, action_id):
        """
        Retrieves an action proposal and its policy validation.
        """

        with self._connection() as connection:

            row = connection.execute(
                """
                SELECT *
                FROM action_records
                WHERE action_id = ?
                """,
                (str(action_id),),
            ).fetchone()

        if row is None:
            return None

        proposal = ActionProposal.model_validate_json(
            row["proposal_json"]
        )

        validation = PolicyValidationResult.model_validate_json(
            row["validation_json"]
        )

        return proposal, validation

    def record_approval(
        self,
        approval: ApprovalRecord,
    ) -> ActionProposal:
        """
        Records a human approval decision.

        Only actions awaiting approval can receive a decision.
        Duplicate decisions are rejected.
        """

        with self._connection() as connection:

            connection.execute("BEGIN IMMEDIATE")

            row = connection.execute(
                """
                SELECT proposal_json, status
                FROM action_records
                WHERE action_id = ?
                """,
                (str(approval.action_id),),
            ).fetchone()

            if row is None:
                raise KeyError(
                    f"Action not found: {approval.action_id}"
                )

            if row["status"] != ActionStatus.PENDING_APPROVAL.value:
                raise ValueError(
                    "Action is not awaiting approval."
                )

            existing = connection.execute(
                """
                SELECT 1
                FROM approval_records
                WHERE action_id = ?
                """,
                (str(approval.action_id),),
            ).fetchone()

            if existing:
                raise ValueError(
                    "An approval decision already exists."
                )

            proposal = ActionProposal.model_validate_json(
                row["proposal_json"]
            )

            new_status = (
                ActionStatus.APPROVED
                if approval.decision == ApprovalDecision.APPROVED
                else ActionStatus.REJECTED
            )

            proposal = proposal.model_copy(
                update={"status": new_status}
            )

            connection.execute(
                """
                INSERT INTO approval_records (
                    action_id,
                    approval_json
                )
                VALUES (?, ?)
                """,
                (
                    str(approval.action_id),
                    approval.model_dump_json(),
                ),
            )

            connection.execute(
                """
                UPDATE action_records
                SET status = ?, proposal_json = ?
                WHERE action_id = ?
                """,
                (
                    new_status.value,
                    proposal.model_dump_json(),
                    str(approval.action_id),
                ),
            )

        return proposal

    def get_approval(self, action_id):
        """
        Retrieves the recorded human approval decision.
        """

        with self._connection() as connection:

            row = connection.execute(
                """
                SELECT approval_json
                FROM approval_records
                WHERE action_id = ?
                """,
                (str(action_id),),
            ).fetchone()

        if row is None:
            return None

        return ApprovalRecord.model_validate_json(
            row["approval_json"]
        )

    def create_execution(
        self,
        record: ExecutionRecord,
    ) -> bool:
        """
        Reserves an idempotency key before calling the simulated API.

        Returns False when the key has already been reserved.
        """

        with self._connection() as connection:

            try:
                connection.execute(
                    """
                    INSERT INTO execution_records (
                        execution_id,
                        action_id,
                        idempotency_key,
                        status,
                        execution_json
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        str(record.execution_id),
                        str(record.action_id),
                        record.idempotency_key,
                        record.status.value,
                        record.model_dump_json(),
                    ),
                )

                return True

            except sqlite3.IntegrityError:
                return False

    def get_execution_by_idempotency_key(
        self,
        idempotency_key: str,
    ):
        """
        Retrieves an existing execution using its idempotency key.
        """

        with self._connection() as connection:

            row = connection.execute(
                """
                SELECT execution_json
                FROM execution_records
                WHERE idempotency_key = ?
                """,
                (idempotency_key,),
            ).fetchone()

        if row is None:
            return None

        return ExecutionRecord.model_validate_json(
            row["execution_json"]
        )

    def update_execution(
        self,
        record: ExecutionRecord,
        action_status: ActionStatus,
    ) -> None:
        """
        Updates the execution record and corresponding action status
        within one database transaction.
        """

        with self._connection() as connection:

            row = connection.execute(
                """
                SELECT proposal_json
                FROM action_records
                WHERE action_id = ?
                """,
                (str(record.action_id),),
            ).fetchone()

            if row is None:
                raise KeyError(
                    f"Action not found: {record.action_id}"
                )

            proposal = ActionProposal.model_validate_json(
                row["proposal_json"]
            )

            proposal = proposal.model_copy(
                update={"status": action_status}
            )

            connection.execute(
                """
                UPDATE execution_records
                SET status = ?, execution_json = ?
                WHERE execution_id = ?
                """,
                (
                    record.status.value,
                    record.model_dump_json(),
                    str(record.execution_id),
                ),
            )

            connection.execute(
                """
                UPDATE action_records
                SET status = ?, proposal_json = ?
                WHERE action_id = ?
                """,
                (
                    action_status.value,
                    proposal.model_dump_json(),
                    str(record.action_id),
                ),
            )