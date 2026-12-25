from datetime import date

from app.agent.trade_intake_graph import (
    build_trade_intake_graph,
)
from app.decision.exception_detector import ExceptionDetector
from app.domain.enums import (
    ExceptionType,
    SettlementStatus,
    TradeIntakeStatus,
)
from app.domain.schemas import (
    SettlementStatusRecord,
)
from app.infrastructure.repositories.exception_repository import (
    SQLiteExceptionRepository,
)
from app.infrastructure.repositories.trade_repository import (
    InMemoryTradeRepository,
)

def create_trade_input():
    return {
        "trade_id": "TRD001",
        "instrument": "GOVERNMENT_BOND",
        "quantity": 100,
        "price": 98.5,
        "currency": "INR",
        "trade_date": date(2026, 12, 9).isoformat(),
        "settlement_date": date(2026, 12, 11).isoformat(),
        "counterparty": "BANK_A",
        "source_system": "TEST_SYSTEM",
    }

def create_graph(tmp_path, repository=None):

    trade_repository = repository or InMemoryTradeRepository()

    exception_repository = SQLiteExceptionRepository(
        str(tmp_path / "exceptions.db")
    )

    graph = build_trade_intake_graph(
        trade_repository=trade_repository,
        exception_repository=exception_repository,
        exception_detector=ExceptionDetector(),
    )

    return graph, trade_repository, exception_repository

def execute(graph, payload=None):

    return graph.invoke({
        "incoming_trade": payload or create_trade_input(),
        "errors": [],
        "missing_data": [],
        "detected_exceptions": [],
    })

def test_detects_settlement_instruction_mismatch(tmp_path):

    graph, _, exception_repository = create_graph(tmp_path)

    result = execute(graph)

    assert result["status"] == (
        TradeIntakeStatus.EXCEPTIONS_DETECTED.value
    )

    assert len(result["detected_exceptions"]) == 1

    exception = result["detected_exceptions"][0]

    assert exception.category == (
        ExceptionType.SETTLEMENT_INSTRUCTION_MISMATCH
    )

    assert exception.evidence[0].field_name == "settlement_date"

    persisted = exception_repository.get_by_trade("TRD001")

    assert len(persisted) == 1
    assert persisted[0].exception_id == exception.exception_id

def test_detects_trade_confirmation_mismatch(tmp_path):

    repository = InMemoryTradeRepository()

    repository.confirmations["TRD001"] = (
        repository.confirmations["TRD001"].model_copy(
            update={"quantity": 90}
        )
    )

    graph, _, _ = create_graph(
        tmp_path,
        repository,
    )

    result = execute(graph)

    assert result["status"] == (
        TradeIntakeStatus.EXCEPTIONS_DETECTED.value
    )

    categories = {
        item.category
        for item in result["detected_exceptions"]
    }

    assert ExceptionType.TRADE_CONFIRMATION_MISMATCH in categories

def test_detects_settlement_failure(tmp_path):

    repository = InMemoryTradeRepository()

    repository.save_settlement_status(
        SettlementStatusRecord(
            trade_id="TRD001",
            status=SettlementStatus.FAILED,
            reference="FAILED-001",
        )
    )

    graph, _, _ = create_graph(
        tmp_path,
        repository,
    )

    result = execute(graph)

    categories = {
        item.category
        for item in result["detected_exceptions"]
    }

    assert ExceptionType.SETTLEMENT_FAILURE in categories

def test_detects_multiple_exceptions_for_one_trade(tmp_path):

    repository = InMemoryTradeRepository()

    repository.confirmations["TRD001"] = (
        repository.confirmations["TRD001"].model_copy(
            update={"quantity": 90}
        )
    )

    repository.save_settlement_status(
        SettlementStatusRecord(
            trade_id="TRD001",
            status=SettlementStatus.FAILED,
        )
    )

    graph, _, _ = create_graph(
        tmp_path,
        repository,
    )

    result = execute(graph)

    categories = {
        item.category
        for item in result["detected_exceptions"]
    }

    assert len(categories) == 3

    assert ExceptionType.TRADE_CONFIRMATION_MISMATCH in categories
    assert ExceptionType.SETTLEMENT_INSTRUCTION_MISMATCH in categories
    assert ExceptionType.SETTLEMENT_FAILURE in categories

def test_no_exception_found(tmp_path):

    repository = InMemoryTradeRepository()

    repository.settlement_instructions["TRD001"] = (
        repository.settlement_instructions["TRD001"].model_copy(
            update={
                "settlement_date": date(2026, 12, 11)
            }
        )
    )

    graph, _, _ = create_graph(
        tmp_path,
        repository,
    )

    result = execute(graph)

    assert result["status"] == (
        TradeIntakeStatus.NO_EXCEPTION.value
    )

    assert result["detected_exceptions"] == []

def test_invalid_trade_intake(tmp_path):

    graph, _, _ = create_graph(tmp_path)

    payload = create_trade_input()
    payload["quantity"] = -10

    result = execute(graph, payload)

    assert result["status"] == (
        TradeIntakeStatus.FAILED.value
    )

    assert result["errors"]

def test_missing_records_are_reported(tmp_path):

    repository = InMemoryTradeRepository()

    repository.confirmations.clear()
    repository.settlement_instructions.clear()
    repository.settlement_statuses.clear()

    graph, _, _ = create_graph(
        tmp_path,
        repository,
    )

    result = execute(graph)

    assert result["status"] == (
        TradeIntakeStatus.MISSING_DATA.value
    )

    assert len(result["missing_data"]) == 3

def test_duplicate_detection_does_not_duplicate_database_rows(
    tmp_path,
):

    graph, _, exception_repository = create_graph(tmp_path)

    first = execute(graph)
    second = execute(graph)

    persisted = exception_repository.get_by_trade("TRD001")

    assert len(first["detected_exceptions"]) == 1
    assert len(second["detected_exceptions"]) == 1
    assert len(persisted) == 1

    assert (
        first["detected_exceptions"][0].exception_id
        == second["detected_exceptions"][0].exception_id
    )