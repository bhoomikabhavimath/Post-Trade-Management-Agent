from datetime import date

from app.agent.graph import build_investigation_graph
from app.domain.enums import (
    ExceptionType,
    InvestigationStatus,
)
from app.infrastructure.repositories.trade_repository import (
    InMemoryTradeRepository,
)
from app.domain.schemas import TradeRecord


def create_initial_state():

    return {
        "run_id": "RUN001",
        "correlation_id": "CORR001",
        "exception_id": "EXC001",
        "exception_type": ExceptionType.SETTLEMENT_INSTRUCTION_MISMATCH,
        "trade_id": "TRD001",
        "source_system": "SETTLEMENT_SYSTEM",
        "description": "Settlement date mismatch",
        "errors": [],
    }


def test_settlement_date_mismatch():

    graph = build_investigation_graph()

    result = graph.invoke(create_initial_state())

    assert result["status"] == (
        InvestigationStatus.INVESTIGATION_REQUIRED
    )

    assert len(result["discrepancies"]) == 1

    assert result["discrepancies"][0].field_name == (
        "settlement_date"
    )


def test_invalid_exception_input():

    graph = build_investigation_graph()

    state = create_initial_state()

    state["exception_id"] = None

    result = graph.invoke(state)

    assert result["status"] == InvestigationStatus.FAILED

    assert len(result["errors"]) > 0


def test_trade_not_found():

    graph = build_investigation_graph()

    state = create_initial_state()
    state["trade_id"] = "UNKNOWN_TRADE"

    result = graph.invoke(state)

    assert result["status"] == InvestigationStatus.FAILED

    assert "Trade record not found" in result["errors"][0]


def test_no_discrepancy():

    repository = InMemoryTradeRepository()

    repository.settlement_instructions["TRD001"].settlement_date = (
        date(2026, 12, 11)
    )

    graph = build_investigation_graph(repository)

    result = graph.invoke(create_initial_state())

    assert result["status"] == InvestigationStatus.NO_DISCREPANCY

    assert result["discrepancies"] == []