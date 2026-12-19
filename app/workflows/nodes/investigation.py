
from app.agent.investigation_agent import InvestigationAgent
from app.agent.state import InvestigationState
from app.domain.enums import InvestigationStatus


def build_llm_investigation_node(
    agent: InvestigationAgent,
):
    """
    Create a LangGraph node backed by the investigation agent.
    """

    def llm_investigation_node(
        state: InvestigationState,
    ) -> dict:

        # Ask the agent to analyse the available evidence.
        analysis = agent.analyze(state)

        # Return only the state fields this node updates.
        return {
            "analysis": analysis,
            "root_cause": analysis.root_cause,
            "root_cause_confidence": (
                analysis.root_cause_confidence
            ),
            "evidence_used": analysis.evidence_used,
            "reasoning_summary": analysis.reasoning_summary,
            "recommended_action": analysis.recommended_action,
            "recommendation_rationale": (
                analysis.recommendation_rationale
            ),
            "missing_information": analysis.missing_information,
            "requires_human_review": True,
            "current_step": "llm_investigation",
            "next_step": "end",
            "status": InvestigationStatus.INVESTIGATION_REQUIRED,
            "investigation_message": analysis.reasoning_summary,
        }

    return llm_investigation_node
