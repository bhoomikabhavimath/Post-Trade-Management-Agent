from datetime import date
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.domain.enums import (
    ExceptionType,
    InvestigationStatus,
    SettlementStatus
)
from app.domain.enums import (
    ExceptionType,
    InvestigationStatus,
    SettlementStatus,
)


class ExceptionIntake(BaseModel):
    """
    Represents an incoming post-trade exception.
    """

    exception_id: str
    exception_type: ExceptionType
    trade_id: str

    source_system: str
    description: Optional[str] = None


class TradeRecord(BaseModel):
    """
    Internal trade record.
    """

    trade_id: str
    instrument: str
    quantity: float = Field(gt=0)
    price: float = Field(gt=0)
    currency: str

    trade_date: date
    settlement_date: date

    counterparty: str


class ConfirmationRecord(BaseModel):
    """
    Counterparty trade confirmation.
    """

    confirmation_id: str
    trade_id: str

    instrument: str
    quantity: float = Field(gt=0)
    price: float = Field(gt=0)
    currency: str

    settlement_date: date
    counterparty: str


class SettlementInstruction(BaseModel):
    """
    Settlement instruction submitted for a trade.
    """

    instruction_id: str
    trade_id: str

    settlement_date: date
    quantity: float = Field(gt=0)
    currency: str

    counterparty: str


class Discrepancy(BaseModel):
    """
    Represents a difference identified between two records.
    """

    field_name: str

    internal_value: str
    external_value: str

    description: str


class InvestigationResult(BaseModel):
    """
    Output of the initial investigation workflow.
    """

    trade_id: str
    status: InvestigationStatus

    discrepancies: list[Discrepancy] = Field(
        default_factory=list
    )

    message: Optional[str] = None


class InvestigationAnalysis(BaseModel):
    """
    Structured output produced by the LLM investigation step.

    This is an analytical recommendation only. It is not an instruction
    to execute a financial-system change.
    """

    model_config = ConfigDict(extra="forbid")

    root_cause: str = Field(
        description=(
            "Most likely root cause, based only on supplied evidence."
        )
    )

    root_cause_confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Confidence score between 0 and 1.",
    )

    evidence_used: list[str] = Field(
        description=(
            "Identifiers of supplied evidence used in the analysis."
        )
    )

    reasoning_summary: str = Field(
        min_length=10,
        description=(
            "Concise explanation connecting the evidence to the root cause."
        ),
    )

    recommended_action: str = Field(
        min_length=5,
        description=(
            "A proposed operational next step. Do not claim it was executed."
        ),
    )

    recommendation_rationale: str = Field(
        min_length=10,
        description=(
            "Why the proposed action is appropriate given the evidence."
        ),
    )

    missing_information: list[str] = Field(
        default_factory=list,
        description=(
            "Information that is required but unavailable in the supplied evidence."
        ),
    )

    requires_human_review: bool = True

from pydantic import ConfigDict

class SettlementStatusRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trade_id: str = Field(min_length=1)
    status: SettlementStatus
    reference: Optional[str] = None

class TradeIntake(BaseModel):
    """
    An incoming trade submitted to the PTM application.
    """

    model_config = ConfigDict(extra="forbid")

    trade_id: str = Field(min_length=1, max_length=100)
    instrument: str = Field(min_length=1)
    quantity: float = Field(gt=0)
    price: float = Field(gt=0)
    currency: str = Field(min_length=3, max_length=3)

    trade_date: date
    settlement_date: date

    counterparty: str = Field(min_length=1)
    source_system: str = Field(
        default="INTERNAL_POST_TRADE_SYSTEM",
        min_length=1,
    )

    def to_trade_record(self) -> TradeRecord:
        return TradeRecord(
            trade_id=self.trade_id,
            instrument=self.instrument,
            quantity=self.quantity,
            price=self.price,
            currency=self.currency,
            trade_date=self.trade_date,
            settlement_date=self.settlement_date,
            counterparty=self.counterparty,
        )