
from app.agent.graph import build_investigation_graph
from app.domain.enums import (
    ExceptionType,
    InvestigationStatus,
)
from app.domain.schemas import InvestigationAnalysis


class FakeAgent:
    """
    Simulates the investigation agent for graph integration tests.
    """

    def analyze(self, state):

        return InvestigationAnalysis(
            root_cause=(
                "The settlement instruction date differs "
                "from the internal trade date."
            ),
            root_cause_confidence=0.9,
            evidence_used=[
                "trade_record",
                "settlement_instruction",
                "discrepancy_0",
            ],
            reasoning_summary=(
                "The internal and external settlement dates "
                "do not match."
            ),
            recommended_action=(
                "Ask operations to verify the authoritative "
                "settlement date."
            ),
            recommendation_rationale=(
                "The supplied records conflict and require "
                "operational confirmation."
            ),
            missing_information=[
                "Authoritative counterparty confirmation"
            ],
            requires_human_review=True,
        )


def initial_state():
    return {
        "run_id": "RUN001",
        "correlation_id": "CORR001",
        "exception_id": "EXC001",
        "exception_type": (
            ExceptionType.SETTLEMENT_INSTRUCTION_MISMATCH
        ),
        "trade_id": "TRD001",
        "source_system": "SETTLEMENT_SYSTEM",
        "description": "Settlement date mismatch",
        "errors": [],
    }


def test_graph_invokes_injected_investigation_agent():

    graph = build_investigation_graph(
        investigation_agent=FakeAgent()
    )

    result = graph.invoke(initial_state())

    assert result["status"] == (
        InvestigationStatus.INVESTIGATION_REQUIRED
    )

    assert result["root_cause_confidence"] == 0.9

    assert result["requires_human_review"] is True

    assert (
        "verify the authoritative settlement date"
        in result["recommended_action"]
    )

    assert result["analysis"].root_cause.startswith(
        "The settlement instruction"
    )

    assert result["current_step"] == "llm_investigation"
