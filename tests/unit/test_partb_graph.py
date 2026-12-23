from app.agent.graph import build_investigation_graph
from app.domain.action_schemas import ActionProposal
from app.domain.enums import (
    ActionStatus,
    ExceptionType,
    InvestigationStatus,
)
from app.domain.schemas import InvestigationAnalysis
from app.decision.action_planner import ActionPlanner
from app.decision.policy_engine import PolicyEngine
from app.infrastructure.repositories.action_repository import (
    SQLiteActionRepository,
)
from app.infrastructure.repositories.trade_repository import (
    InMemoryTradeRepository,
)


class FakeAgent:

    def analyze(self, state):

        return InvestigationAnalysis(
            root_cause="Settlement instruction date mismatch.",
            root_cause_confidence=0.95,
            evidence_used=[
                "trade_record",
                "confirmation_record",
                "settlement_instruction",
                "discrepancy_0",
            ],
            reasoning_summary=(
                "The settlement instruction differs from "
                "the trade and counterparty confirmation."
            ),
            recommended_action="Correct the settlement instruction.",
            recommendation_rationale=(
                "The internal trade and confirmation agree."
            ),
            requires_human_review=True,
        )


class FakePolicyRetriever:

    def retrieve(self, *, exception_type, query, limit=5):

        return [
            {
                "policy_id": "POL-SET-001",
                "document_name": "Settlement Instruction Policy",
                "section": "Rules",
                "version": "1.0",
                "content": (
                    "Verify trade and confirmation before correction."
                ),
                "exception_type": exception_type,
            }
        ]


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


def test_part_b_graph_creates_pending_approval(tmp_path):

    trade_repository = InMemoryTradeRepository()

    action_repository = SQLiteActionRepository(
        str(tmp_path / "actions.db")
    )

    graph = build_investigation_graph(
        repository=trade_repository,
        investigation_agent=FakeAgent(),
        policy_retriever=FakePolicyRetriever(),
        action_planner=ActionPlanner(),
        policy_engine=PolicyEngine(),
        action_repository=action_repository,
    )

    result = graph.invoke(initial_state())

    assert result["status"] == (
        InvestigationStatus.INVESTIGATION_REQUIRED
    )

    assert result["action_status"] == ActionStatus.PENDING_APPROVAL

    assert result["approval_request_id"] is not None

    proposal, validation = action_repository.get_action(
        result["approval_request_id"]
    )

    assert proposal.status == ActionStatus.PENDING_APPROVAL
    assert validation.decision.value == "allowed"