
from typing import Optional, TypedDict

from app.domain.enums import (
    ExceptionType,
    InvestigationStatus,
)
from app.domain.schemas import (
    ConfirmationRecord,
    Discrepancy,
    InvestigationAnalysis,
    SettlementInstruction,
    TradeRecord,
)


class InvestigationState(TypedDict, total=False):
    """
    Shared business investigation state.

    This is separate from the run lifecycle stored in SQLite.
    """

    run_id: str
    correlation_id: str

    exception_id: str
    exception_type: ExceptionType
    trade_id: str
    description: Optional[str]
    source_system: str

    status: InvestigationStatus
    current_step: str
    next_step: str

    errors: list[str]
    error_type: Optional[str]
    failed_node: Optional[str]
    investigation_message: Optional[str]

    trade_record: Optional[TradeRecord]
    confirmation_record: Optional[ConfirmationRecord]
    settlement_instruction: Optional[SettlementInstruction]

    discrepancies: list[Discrepancy]

    # Phase 4A: LLM investigation output.
    analysis: Optional[InvestigationAnalysis]
    root_cause: Optional[str]
    root_cause_confidence: Optional[float]
    evidence_used: list[str]
    reasoning_summary: Optional[str]
    recommended_action: Optional[str]
    recommendation_rationale: Optional[str]
    missing_information: list[str]
    requires_human_review: bool
