
from datetime import date

import pytest

from app.agent.investigation_agent import InvestigationAgent
from app.domain.schemas import (
    InvestigationAnalysis,
    TradeRecord,
    Discrepancy,
)


class FakeStructuredModel:
    """
    Simulates a structured chat model without calling OpenAI.
    """

    def __init__(self, response):
        self.response = response
        self.messages = None

    def invoke(self, messages):
        self.messages = messages
        return self.response


def make_state():
    return {
        "exception_id": "EXC001",
        "exception_type": "settlement_instruction_mismatch",
        "trade_id": "TRD001",
        "source_system": "SETTLEMENT_SYSTEM",
        "description": "Settlement date mismatch",

        "trade_record": TradeRecord(
            trade_id="TRD001",
            instrument="GOVERNMENT_BOND",
            quantity=100,
            price=98.5,
            currency="INR",
            trade_date=date(2026, 12, 9),
            settlement_date=date(2026, 12, 11),
            counterparty="BANK_A",
        ),

        "discrepancies": [
            Discrepancy(
                field_name="settlement_date",
                internal_value="2026-12-11",
                external_value="2026-12-12",
                description="settlement_date mismatch detected",
            )
        ],
    }


def valid_analysis(**overrides):
    values = {
        "root_cause": (
            "The settlement instruction contains a date that "
            "differs from the internal trade record."
        ),
        "root_cause_confidence": 0.85,
        "evidence_used": [
            "trade_record",
            "discrepancy_0",
        ],
        "reasoning_summary": (
            "The internal trade record shows 2026-12-11 "
            "while the instruction shows 2026-12-12."
        ),
        "recommended_action": (
            "Request operations to verify the intended "
            "settlement date against the authoritative confirmation."
        ),
        "recommendation_rationale": (
            "The available records conflict and do not establish "
            "which date is authoritative."
        ),
        "missing_information": [
            "Authoritative counterparty confirmation"
        ],
        "requires_human_review": True,
    }

    values.update(overrides)

    return InvestigationAnalysis(**values)


def test_agent_returns_structured_analysis_and_builds_prompt():
    model = FakeStructuredModel(valid_analysis())

    agent = InvestigationAgent(model)

    result = agent.analyze(make_state())

    assert result.root_cause_confidence == 0.85

    assert "discrepancy_0" in result.evidence_used

    assert model.messages[0][0] == "system"

    assert model.messages[1][0] == "human"


def test_agent_rejects_model_citations_not_in_supplied_evidence():
    model = FakeStructuredModel(
        valid_analysis(
            evidence_used=["made_up_record"]
        )
    )

    agent = InvestigationAgent(model)

    with pytest.raises(
        ValueError,
        match="not supplied",
    ):
        agent.analyze(make_state())


def test_agent_forces_human_review():
    model = FakeStructuredModel(
        valid_analysis(
            requires_human_review=False
        )
    )

    agent = InvestigationAgent(model)

    result = agent.analyze(make_state())

    assert result.requires_human_review is True
