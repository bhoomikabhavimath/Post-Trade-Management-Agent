from app.agent.trade_intake_state import TradeIntakeState
from app.domain.enums import TradeIntakeStatus

def build_trade_record_retrieval_node(repository):

    def retrieve_trade_records(
        state: TradeIntakeState,
    ) -> dict:

        trade = state["trade_record"]

        # Store the incoming trade in the repository.
        repository.save_trade(trade)

        trade_id = trade.trade_id

        confirmation = repository.get_confirmation(
            trade_id
        )

        instruction = repository.get_settlement_instruction(
            trade_id
        )

        settlement_status = repository.get_settlement_status(
            trade_id
        )

        return {
            "trade_record": trade,
            "confirmation_record": confirmation,
            "settlement_instruction": instruction,
            "settlement_status": settlement_status,
            "status": TradeIntakeStatus.RECORDS_RETRIEVED.value,
            "current_step": "retrieve_records",
            "next_step": "detect_exceptions",
        }

    return retrieve_trade_records