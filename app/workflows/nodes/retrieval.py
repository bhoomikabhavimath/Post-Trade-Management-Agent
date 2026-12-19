from app.agent.state import InvestigationState
from app.domain.enums import (
    ExceptionType,
    InvestigationStatus,
)
from app.infrastructure.repositories.trade_repository import (
    InMemoryTradeRepository,
)


def build_retrieval_node(repository: InMemoryTradeRepository):

    def retrieve_records_node(
        state: InvestigationState,
    ) -> dict:

        trade_id = state["trade_id"]

        trade = repository.get_trade(trade_id)

        if trade is None:
            return {
                "status": InvestigationStatus.FAILED,
                "errors": [
                    f"Trade record not found: {trade_id}"
                ],
                "next_step": "end",
            }

        confirmation = repository.get_confirmation(trade_id)
        instruction = repository.get_settlement_instruction(
            trade_id
        )

        exception_type = state["exception_type"]

        if (
            exception_type
            == ExceptionType.TRADE_CONFIRMATION_MISMATCH
            and confirmation is None
        ):
            return {
                "status": InvestigationStatus.MISSING_DATA,
                "errors": ["Confirmation record not found"],
                "next_step": "end",
            }

        if (
            exception_type
            == ExceptionType.SETTLEMENT_INSTRUCTION_MISMATCH
            and instruction is None
        ):
            return {
                "status": InvestigationStatus.MISSING_DATA,
                "errors": ["Settlement instruction not found"],
                "next_step": "end",
            }

        if (
            exception_type
            == ExceptionType.SETTLEMENT_FAILURE
            and instruction is None
        ):
            return {
                "status": InvestigationStatus.MISSING_DATA,
                "errors": ["Settlement instruction not found"],
                "next_step": "end",
            }

        return {
            "trade_record": trade,
            "confirmation_record": confirmation,
            "settlement_instruction": instruction,
            "status": InvestigationStatus.INVESTIGATING,
            "next_step": "compare_records",
        }

    return retrieve_records_node