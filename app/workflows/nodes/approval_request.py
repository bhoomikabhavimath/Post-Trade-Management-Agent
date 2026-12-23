from app.agent.state import InvestigationState


def build_approval_request_node(action_repository):
    def create_approval_request_node(
        state: InvestigationState,
    ) -> dict:

        proposal = state["action_proposal"]
        validation = state["policy_validation"]

        action_repository.save_action(
            proposal,
            validation,
        )

        approval_request_id = None

        if state.get("action_status") == "pending_approval":
            approval_request_id = str(proposal.action_id)

        return {
            "approval_request_id": approval_request_id,
            "current_step": "approval_request",
        }

    return create_approval_request_node