from app.domain.action_schemas import ExecutionRecord
from app.domain.enums import (
    ActionStatus,
    ApprovalDecision,
    PolicyDecision,
)


class ExecutionService:

    def __init__(self, repository, simulated_api):
        self.repository = repository
        self.simulated_api = simulated_api

    def execute_approved_action(self, action_id) -> ExecutionRecord:

        stored = self.repository.get_action(action_id)

        if stored is None:
            raise KeyError(f"Action not found: {action_id}")

        proposal, validation = stored

        if validation.decision != PolicyDecision.ALLOWED:
            raise PermissionError(
                "Policy-blocked actions cannot execute."
            )

        approval = self.repository.get_approval(action_id)

        if (
            approval is None
            or approval.decision != ApprovalDecision.APPROVED
        ):
            raise PermissionError(
                "A recorded human approval is required."
            )

        # Check idempotency before checking the proposal's current
        # status. A previously verified proposal is no longer APPROVED.
        existing = self.repository.get_execution_by_idempotency_key(
            proposal.idempotency_key
        )

        if existing is not None:
            if existing.status == ActionStatus.EXECUTING:
                raise RuntimeError(
                    "Execution is already reserved. "
                    "Reconciliation is required before retrying."
                )

            return existing

        if proposal.status != ActionStatus.APPROVED:
            raise ValueError(
                f"Action is not approved: {proposal.status.value}"
            )

        record = ExecutionRecord(
            action_id=proposal.action_id,
            idempotency_key=proposal.idempotency_key,
            status=ActionStatus.EXECUTING,
            target_system=proposal.target_system,
            request_payload=proposal.changes,
        )

        created = self.repository.create_execution(record)

        if not created:
            existing = self.repository.get_execution_by_idempotency_key(
                proposal.idempotency_key
            )

            if existing is None:
                raise RuntimeError(
                    "Execution reservation conflict."
                )

            return existing

        try:
            response = self.simulated_api.execute(
                proposal,
                proposal.idempotency_key,
            )

            record = record.model_copy(
                update={
                    "status": ActionStatus.EXECUTED,
                    "response_payload": response,
                }
            )

            self.repository.update_execution(
                record,
                ActionStatus.EXECUTED,
            )

            verified, message = self.simulated_api.verify(
                proposal,
                response,
            )

            if not verified:
                record = record.model_copy(
                    update={
                        "status": ActionStatus.FAILED,
                        "verified": False,
                        "verification_message": message,
                    }
                )

                self.repository.update_execution(
                    record,
                    ActionStatus.FAILED,
                )

                return record

            record = record.model_copy(
                update={
                    "status": ActionStatus.VERIFIED,
                    "verified": True,
                    "verification_message": message,
                }
            )

            self.repository.update_execution(
                record,
                ActionStatus.VERIFIED,
            )

            return record

        except Exception as exc:
            failed_record = record.model_copy(
                update={
                    "status": ActionStatus.FAILED,
                    "verified": False,
                    "verification_message": str(exc),
                }
            )

            self.repository.update_execution(
                failed_record,
                ActionStatus.FAILED,
            )

            raise