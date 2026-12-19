from app.agent.state import InvestigationState
from app.domain.enums import (
    ExceptionType,
    InvestigationStatus,
)
from app.domain.schemas import Discrepancy


def _compare_field(
    field_name: str,
    internal_value,
    external_value,
) -> Discrepancy | None:

    if internal_value == external_value:
        return None

    return Discrepancy(
        field_name=field_name,
        internal_value=str(internal_value),
        external_value=str(external_value),
        description=(
            f"{field_name} mismatch detected"
        ),
    )


def compare_records_node(
    state: InvestigationState,
) -> dict:

    trade = state.get("trade_record")
    confirmation = state.get("confirmation_record")
    instruction = state.get("settlement_instruction")

    exception_type = state["exception_type"]

    discrepancies = []

    if exception_type == ExceptionType.TRADE_CONFIRMATION_MISMATCH:

        comparisons = [
            ("instrument", trade.instrument, confirmation.instrument),
            ("quantity", trade.quantity, confirmation.quantity),
            ("price", trade.price, confirmation.price),
            ("currency", trade.currency, confirmation.currency),
            (
                "settlement_date",
                trade.settlement_date,
                confirmation.settlement_date,
            ),
            (
                "counterparty",
                trade.counterparty,
                confirmation.counterparty,
            ),
        ]

    elif exception_type == ExceptionType.SETTLEMENT_INSTRUCTION_MISMATCH:

        comparisons = [
            (
                "settlement_date",
                trade.settlement_date,
                instruction.settlement_date,
            ),
            ("quantity", trade.quantity, instruction.quantity),
            ("currency", trade.currency, instruction.currency),
            (
                "counterparty",
                trade.counterparty,
                instruction.counterparty,
            ),
        ]

    else:

        comparisons = [
            (
                "settlement_date",
                trade.settlement_date,
                instruction.settlement_date,
            ),
            ("quantity", trade.quantity, instruction.quantity),
            ("currency", trade.currency, instruction.currency),
            (
                "counterparty",
                trade.counterparty,
                instruction.counterparty,
            ),
        ]

    for field_name, internal_value, external_value in comparisons:

        discrepancy = _compare_field(
            field_name,
            internal_value,
            external_value,
        )

        if discrepancy:
            discrepancies.append(discrepancy)

    if discrepancies:

        return {
            "discrepancies": discrepancies,
            "status": InvestigationStatus.INVESTIGATION_REQUIRED,
            "next_step": "investigate",
            "investigation_message": (
                "Discrepancies identified. "
                "Further investigation is required."
            ),
        }

    return {
        "discrepancies": [],
        "status": InvestigationStatus.NO_DISCREPANCY,
        "next_step": "end",
        "investigation_message": (
            "No discrepancies identified during record comparison."
        ),
    }