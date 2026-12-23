from app.agent.state import InvestigationState


def build_action_planning_node(planner):
    def create_action_node(
        state: InvestigationState,
    ) -> dict:

        proposal = planner.create_proposal(state)

        return {
            "action_proposal": proposal,
            "action_status": proposal.status,
            "current_step": "action_planning",
        }

    return create_action_node