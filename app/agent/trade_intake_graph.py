from langgraph.graph import END, START, StateGraph

from app.agent.trade_intake_state import TradeIntakeState
from app.domain.enums import TradeIntakeStatus
from app.workflows.nodes.trade_intake import (
    validate_trade_intake_node,
)
from app.workflows.nodes.trade_record_retrieval import (
    build_trade_record_retrieval_node,
)
from app.workflows.nodes.exception_detection import (
    build_exception_detection_node,
)

def route_after_intake(state: TradeIntakeState) -> str:

    if state.get("status") == TradeIntakeStatus.FAILED.value:
        return "end"

    return "retrieve_records"

def build_trade_intake_graph(
    trade_repository,
    exception_repository,
    exception_detector,
    checkpointer=None,
):

    builder = StateGraph(TradeIntakeState)

    builder.add_node(
        "validate_trade_intake",
        validate_trade_intake_node,
    )

    builder.add_node(
        "retrieve_records",
        build_trade_record_retrieval_node(
            trade_repository
        ),
    )

    builder.add_node(
        "detect_exceptions",
        build_exception_detection_node(
            exception_detector,
            exception_repository,
        ),
    )

    builder.add_edge(
        START,
        "validate_trade_intake",
    )

    builder.add_conditional_edges(
        "validate_trade_intake",
        route_after_intake,
        {
            "retrieve_records": "retrieve_records",
            "end": END,
        },
    )

    builder.add_edge(
        "retrieve_records",
        "detect_exceptions",
    )

    builder.add_edge(
        "detect_exceptions",
        END,
    )

    return builder.compile(
        checkpointer=checkpointer,
    )