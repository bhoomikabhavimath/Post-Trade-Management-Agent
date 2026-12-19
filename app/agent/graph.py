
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


class WorkflowNodeError(RuntimeError):
    """
    Identifies which graph node failed while preserving
    the original exception.
    """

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
    """
    Wrap a node to add node-level context to unexpected exceptions.
    """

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


def route_after_intake(
    state: InvestigationState,
) -> str:

    if state.get("status") == InvestigationStatus.FAILED:
        return "end"

    return "retrieve_records"


def route_after_retrieval(
    state: InvestigationState,
) -> str:

    if state.get("status") in (
        InvestigationStatus.FAILED,
        InvestigationStatus.MISSING_DATA,
    ):
        return "end"

    return "compare_records"


def route_after_comparison(
    state: InvestigationState,
) -> str:

    if (
        state.get("status")
        == InvestigationStatus.INVESTIGATION_REQUIRED
    ):
        return "investigate"

    return "end"


def _analysis_not_configured_node(
    state: InvestigationState,
) -> dict:
    """
    Safe compatibility behavior when no OpenAI key is configured.

    Phase 3 deterministic workflow remains runnable without
    an OpenAI account or API key.
    """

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
):
    """
    Build the post-trade investigation graph.

    The investigation agent is injected so that the graph
    does not construct or depend directly on an OpenAI client.
    """

    repository = (
        repository or InMemoryTradeRepository()
    )

    builder = StateGraph(InvestigationState)

    # Node 1: Validate incoming exception.
    builder.add_node(
        "validate_intake",
        _guard_node(
            "validate_intake",
            validate_intake_node,
        ),
    )

    # Node 2: Retrieve the relevant records.
    builder.add_node(
        "retrieve_records",
        _guard_node(
            "retrieve_records",
            build_retrieval_node(repository),
        ),
    )

    # Node 3: Compare the retrieved records.
    builder.add_node(
        "compare_records",
        _guard_node(
            "compare_records",
            compare_records_node,
        ),
    )

    # Node 4: Run LLM investigation when configured.
    investigation_node = (
        build_llm_investigation_node(investigation_agent)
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

    # Define graph entry point.
    builder.add_edge(
        START,
        "validate_intake",
    )

    # Route after intake.
    builder.add_conditional_edges(
        "validate_intake",
        route_after_intake,
        {
            "retrieve_records": "retrieve_records",
            "end": END,
        },
    )

    # Route after retrieval.
    builder.add_conditional_edges(
        "retrieve_records",
        route_after_retrieval,
        {
            "compare_records": "compare_records",
            "end": END,
        },
    )

    # Route after comparison.
    builder.add_conditional_edges(
        "compare_records",
        route_after_comparison,
        {
            "investigate": "investigate",
            "end": END,
        },
    )

    # Part A ends after investigation.
    builder.add_edge(
        "investigate",
        END,
    )

    return builder.compile(
        checkpointer=checkpointer,
    )
