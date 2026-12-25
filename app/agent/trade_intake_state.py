from typing import TypedDict

from app.domain.models import ExceptionRecord
from app.domain.schemas import (
    TradeRecord,
    ConfirmationRecord,
    SettlementInstruction,
    SettlementStatusRecord,
)

class TradeIntakeState(TypedDict, total=False):

    run_id: str
    correlation_id: str

    source_system: str

    incoming_trade: dict
    trade_record: TradeRecord

    confirmation_record: ConfirmationRecord | None
    settlement_instruction: SettlementInstruction | None
    settlement_status: SettlementStatusRecord | None

    detected_exceptions: list[ExceptionRecord]

    errors: list[str]
    missing_data: list[str]

    status: str
    current_step: str
    next_step: str