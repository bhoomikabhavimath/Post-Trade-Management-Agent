from app.domain.action_schemas import (
    ActionProposal,
    PolicyValidationResult,
)
from app.domain.enums import (
    ActionType,
    ExceptionType,
    PolicyDecision,
)


class PolicyEngine:
    """
    Deterministic business-policy enforcement.

    Retrieved policy text provides context and references.
    This engine independently enforces executable constraints.
    """

    def validate(
        self,
        *,
        proposal: ActionProposal,
        state: dict,
    ) -> PolicyValidationResult:

        reasons = []

        retrieved_policy_ids = {
            policy["policy_id"]
            for policy in state.get("retrieved_policies", [])
        }

        referenced_policy_ids = {
            policy.policy_id
            for policy in proposal.policy_refs
        }

        if not retrieved_policy_ids:
            reasons.append(
                "No applicable business policy was retrieved."
            )

        if not referenced_policy_ids.intersection(
            retrieved_policy_ids
        ):
            reasons.append(
                "The proposal does not reference retrieved policy evidence."
            )

        exception_type = state["exception_type"]

        if isinstance(exception_type, ExceptionType):
            exception_type = exception_type.value

        required_policy_by_exception = {
            ExceptionType.SETTLEMENT_INSTRUCTION_MISMATCH.value:
                "POL-SET-001",
            ExceptionType.SETTLEMENT_FAILURE.value:
                "POL-SET-002",
            ExceptionType.TRADE_CONFIRMATION_MISMATCH.value:
                "POL-TRD-001",
        }

        required_policy = required_policy_by_exception.get(
            exception_type
        )

        if (
            required_policy
            and required_policy not in retrieved_policy_ids
        ):
            reasons.append(
                f"Required policy {required_policy} was not retrieved."
            )

        if proposal.action_type == ActionType.UPDATE_SETTLEMENT_INSTRUCTION:
            self._validate_settlement_update(
                proposal,
                state,
                exception_type,
                retrieved_policy_ids,
                reasons,
            )

        elif proposal.action_type == ActionType.REQUEST_COUNTERPARTY_CONFIRMATION:
            if exception_type not in {
                ExceptionType.TRADE_CONFIRMATION_MISMATCH.value,
                ExceptionType.SETTLEMENT_INSTRUCTION_MISMATCH.value,
            }:
                reasons.append(
                    "Counterparty clarification is not applicable "
                    "to this exception type."
                )

        elif proposal.action_type == ActionType.ESCALATE_TO_OPERATIONS:
            if exception_type not in {
                item.value for item in ExceptionType
            }:
                reasons.append(
                    "Unsupported exception type for escalation."
                )

        else:
            reasons.append(
                "Unsupported action type."
            )

        return PolicyValidationResult(
            decision=(
                PolicyDecision.BLOCKED
                if reasons
                else PolicyDecision.ALLOWED
            ),
            reasons=reasons or [
                "Action satisfies the deterministic policy checks."
            ],
            policy_refs=proposal.policy_refs,
        )

    @staticmethod
    def _validate_settlement_update(
        proposal,
        state,
        exception_type,
        retrieved_policy_ids,
        reasons,
    ):
        if exception_type != (
            ExceptionType.SETTLEMENT_INSTRUCTION_MISMATCH.value
        ):
            reasons.append(
                "Settlement instruction updates are not permitted "
                "for this exception type."
            )
            return

        required_policy_id = "POL-SET-001"

        if required_policy_id not in retrieved_policy_ids:
            reasons.append(
                "Settlement instruction correction policy "
                "POL-SET-001 was not retrieved."
            )

        trade = state.get("trade_record")
        confirmation = state.get("confirmation_record")
        instruction = state.get("settlement_instruction")

        if not all([trade, confirmation, instruction]):
            reasons.append(
                "All three records are required for a settlement "
                "instruction correction."
            )
            return

        if trade.settlement_date != confirmation.settlement_date:
            reasons.append(
                "Internal trade and counterparty confirmation "
                "do not agree."
            )

        if instruction.settlement_date == confirmation.settlement_date:
            reasons.append(
                "No settlement date correction is required."
            )

        proposed_date = proposal.changes.get("settlement_date")

        if proposed_date != confirmation.settlement_date.isoformat():
            reasons.append(
                "Proposed date does not match the authoritative "
                "counterparty confirmation."
            )

        if set(proposal.changes) != {"settlement_date"}:
            reasons.append(
                "The proposal contains unsupported field changes."
            )