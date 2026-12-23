import hashlib

from app.domain.action_schemas import (
    ActionProposal,
    PolicyReference,
)
from app.domain.enums import (
    ActionType,
    ExceptionType,
)


class ActionPlanner:
    """
    Converts verified investigation evidence into a constrained
    action proposal.

    This planner does not execute actions and does not use the LLM
    to select arbitrary fields or values.
    """

    def create_proposal(
        self,
        state: dict,
    ) -> ActionProposal:

        exception_type = state["exception_type"]

        if isinstance(exception_type, ExceptionType):
            exception_type = exception_type.value

        trade = state.get("trade_record")
        confirmation = state.get("confirmation_record")
        instruction = state.get("settlement_instruction")

        retrieved_policies = state.get(
            "retrieved_policies", []
        )

        policy_refs = [
            PolicyReference(
                policy_id=policy["policy_id"],
                document_name=policy["document_name"],
                section=policy["section"],
                version=policy["version"],
            )
            for policy in retrieved_policies
        ]

        evidence_refs = list(
            state.get("evidence_used", [])
        )

        evidence_refs.extend(
            f"discrepancy_{index}"
            for index, _ in enumerate(
                state.get("discrepancies", [])
            )
        )

        changes = {}

        if exception_type == ExceptionType.SETTLEMENT_INSTRUCTION_MISMATCH.value:
            action_type, rationale = (
                self._plan_settlement_instruction_action(
                    trade,
                    confirmation,
                    instruction,
                    changes,
                )
            )

        elif exception_type == ExceptionType.TRADE_CONFIRMATION_MISMATCH.value:
            action_type = ActionType.REQUEST_COUNTERPARTY_CONFIRMATION
            rationale = (
                "Trade confirmation mismatch requires counterparty "
                "clarification before any record is changed."
            )

        elif exception_type == ExceptionType.SETTLEMENT_FAILURE.value:
            action_type = ActionType.ESCALATE_TO_OPERATIONS
            rationale = (
                "Settlement failure requires operational investigation. "
                "The system must not blindly resubmit the instruction."
            )

        else:
            raise ValueError(
                f"Unsupported exception type: {exception_type}"
            )

        run_id = str(state["run_id"])
        trade_id = str(state["trade_id"])

        idempotency_source = (
            f"{run_id}:{trade_id}:{action_type.value}"
        )

        idempotency_key = hashlib.sha256(
            idempotency_source.encode("utf-8")
        ).hexdigest()

        return ActionProposal(
            run_id=run_id,
            exception_id=str(state["exception_id"]),
            trade_id=trade_id,
            action_type=action_type,
            target_system="SIMULATED_SETTLEMENT_SYSTEM",
            changes=changes,
            rationale=rationale,
            evidence_refs=sorted(set(evidence_refs)),
            policy_refs=policy_refs,
            idempotency_key=idempotency_key,
        )

    @staticmethod
    def _plan_settlement_instruction_action(
        trade,
        confirmation,
        instruction,
        changes: dict,
    ):
        if trade is None or confirmation is None or instruction is None:
            return (
                ActionType.REQUEST_COUNTERPARTY_CONFIRMATION,
                "Required records are missing. Obtain authoritative "
                "confirmation before proposing a correction.",
            )

        # The internal trade and counterparty confirmation must agree.
        if trade.settlement_date != confirmation.settlement_date:
            return (
                ActionType.REQUEST_COUNTERPARTY_CONFIRMATION,
                "The internal trade and counterparty confirmation "
                "disagree. Clarification is required.",
            )

        if instruction.settlement_date == confirmation.settlement_date:
            return (
                ActionType.ESCALATE_TO_OPERATIONS,
                "The settlement instruction does not show a date "
                "mismatch against the authoritative confirmation. "
                "Further operational investigation is required.",
            )

        changes["settlement_date"] = (
            confirmation.settlement_date.isoformat()
        )

        return (
            ActionType.UPDATE_SETTLEMENT_INSTRUCTION,
            "The internal trade and counterparty confirmation agree "
            "on the settlement date, while the settlement instruction "
            "contains a different date. A correction is proposed.",
        )