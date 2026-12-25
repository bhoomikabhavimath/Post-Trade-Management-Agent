from collections.abc import Callable
from typing import Any

from langgraph.graph import END, START, StateGraph

from app.agent.state import InvestigationState
from app.domain.enums import InvestigationStatus
from app.infrastructure.repositories.trade_repository import (
    InMemoryTradeRepository,
)
from app.workflows.nodes.comparison import compare_records_node
from app.workflows.nodes.intake import validate_intake_node
from app.workflows.nodes.retrieval import build_retrieval_node
from app.workflows.nodes.investigation import (
    build_llm_investigation_node,
)
from app.workflows.nodes.policy_retrieval import (
    build_policy_retrieval_node,
)
from app.workflows.nodes.action_planning import (
    build_action_planning_node,
)
from app.workflows.nodes.policy_validation import (
    build_policy_validation_node,
)
from app.workflows.nodes.approval_request import (
    build_approval_request_node,
)


class WorkflowNodeError(RuntimeError):

    def __init__(
        self,
        node_name: str,
        original_error: Exception,
    ) -> None:

        super().__init__(
            f"Node '{node_name}' failed: {original_error}"
        )

        self.node_name = node_name
        self.original_error = original_error


def _guard_node(
    node_name: str,
    node: Callable,
) -> Callable:

    def guarded_node(
        state: InvestigationState,
    ) -> dict[str, Any]:

        try:
            return node(state)

        except Exception as exc:
            raise WorkflowNodeError(
                node_name,
                exc,
            ) from exc

    return guarded_node


def route_after_intake(state: InvestigationState) -> str:

    if state.get("status") == InvestigationStatus.FAILED:
        return "end"

    return "retrieve_records"


def route_after_retrieval(state: InvestigationState) -> str:

    if state.get("status") in (
        InvestigationStatus.FAILED,
        InvestigationStatus.MISSING_DATA,
    ):
        return "end"

    return "compare_records"


def route_after_comparison(state: InvestigationState) -> str:

    if (
        state.get("status")
        == InvestigationStatus.INVESTIGATION_REQUIRED
    ):
        return "investigate"

    return "end"


def _analysis_not_configured_node(
    state: InvestigationState,
) -> dict:

    return {
        "current_step": "investigate",
        "next_step": "agent_investigation_not_configured",
        "investigation_message": (
            "Discrepancies identified. LLM analysis was not run "
            "because OPENAI_API_KEY is not configured. "
            "No corrective action was executed."
        ),
        "requires_human_review": True,
    }


def build_investigation_graph(
    repository=None,
    checkpointer=None,
    investigation_agent=None,
    policy_retriever=None,
    action_planner=None,
    policy_engine=None,
    action_repository=None,
    execution_manager=None,
):

    repository = repository or InMemoryTradeRepository()

    builder = StateGraph(InvestigationState)

    builder.add_node(
        "validate_intake",
        _guard_node(
            "validate_intake",
            validate_intake_node,
        ),
    )

    builder.add_node(
        "retrieve_records",
        _guard_node(
            "retrieve_records",
            build_retrieval_node(repository),
        ),
    )

    builder.add_node(
        "compare_records",
        _guard_node(
            "compare_records",
            compare_records_node,
        ),
    )

    investigation_node = (
        build_llm_investigation_node(
            investigation_agent,
            execution_manager,
        )
        if investigation_agent is not None
        else _analysis_not_configured_node
    )

    builder.add_node(
        "investigate",
        _guard_node(
            "investigate",
            investigation_node,
        ),
    )

    part_b_enabled = all([
        policy_retriever,
        action_planner,
        policy_engine,
        action_repository,
    ])

    if part_b_enabled:

        builder.add_node(
            "retrieve_policies",
            _guard_node(
                "retrieve_policies",
                build_policy_retrieval_node(policy_retriever),
            ),
        )

        builder.add_node(
            "plan_action",
            _guard_node(
                "plan_action",
                build_action_planning_node(action_planner),
            ),
        )

        builder.add_node(
            "validate_action",
            _guard_node(
                "validate_action",
                build_policy_validation_node(policy_engine),
            ),
        )

        builder.add_node(
            "create_approval_request",
            _guard_node(
                "create_approval_request",
                build_approval_request_node(action_repository),
            ),
        )

    builder.add_edge(START, "validate_intake")

    builder.add_conditional_edges(
        "validate_intake",
        route_after_intake,
        {
            "retrieve_records": "retrieve_records",
            "end": END,
        },
    )

    builder.add_conditional_edges(
        "retrieve_records",
        route_after_retrieval,
        {
            "compare_records": "compare_records",
            "end": END,
        },
    )

    builder.add_conditional_edges(
        "compare_records",
        route_after_comparison,
        {
            "investigate": "investigate",
            "end": END,
        },
    )

    if part_b_enabled:
        builder.add_edge("investigate", "retrieve_policies")
        builder.add_edge("retrieve_policies", "plan_action")
        builder.add_edge("plan_action", "validate_action")
        builder.add_edge("validate_action", "create_approval_request")
        builder.add_edge("create_approval_request", END)
    else:
        builder.add_edge("investigate", END)

    return builder.compile(checkpointer=checkpointer)