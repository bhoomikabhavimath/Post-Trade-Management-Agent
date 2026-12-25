from app.agent.investigation_agent import InvestigationAgent
from app.agent.state import InvestigationState
from app.core.execution_context import AgentInvocationContext
from app.domain.enums import InvestigationStatus
from app.harness.execution_manager import AgentExecutionManager


def build_llm_investigation_node(
    agent: InvestigationAgent,
    execution_manager: AgentExecutionManager | None = None,
):
    """
    Create a LangGraph node backed by the investigation agent.

    If an execution manager is provided, all agent invocations
    pass through the harness.
    """

    def llm_investigation_node(
        state: InvestigationState,
    ) -> dict:

        if execution_manager is None:
            analysis = agent.analyze(state)

        else:

            context_data = state.get(
                "agent_context",
                {},
            )

            context = AgentInvocationContext(
                run_id=context_data["run_id"],
                correlation_id=context_data["correlation_id"],
                exception_id=context_data["exception_id"],
                trade_id=context_data["trade_id"],
                metadata=context_data.get("metadata", {}),
            )

            analysis = execution_manager.execute(
                agent_name="investigation",
                context=context,
                operation=lambda registered_agent, invocation_context: (
                    registered_agent.analyze(state)
                ),
            )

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