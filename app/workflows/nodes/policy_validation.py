
from app.agent.state import InvestigationState
from app.domain.enums import (
    ActionStatus,
    PolicyDecision,
)


def build_policy_validation_node(policy_engine):
    def validate_action_node(
        state: InvestigationState,
    ) -> dict:

        proposal = state["action_proposal"]

        result = policy_engine.validate(
            proposal=proposal,
            state=state,
        )

        if result.decision == PolicyDecision.ALLOWED:
            action_status = ActionStatus.PENDING_APPROVAL
        else:
            action_status = ActionStatus.POLICY_REJECTED

        # Keep the proposal's own status consistent
        # with the policy-validation outcome.
        updated_proposal = proposal.model_copy(
            update={"status": action_status}
        )

        return {
            "action_proposal": updated_proposal,
            "policy_validation": result,
            "action_status": action_status,
            "current_step": "policy_validation",
        }

    return validate_action_node
