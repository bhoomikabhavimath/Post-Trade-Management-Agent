from pydantic import ValidationError

from app.agent.trade_intake_state import TradeIntakeState
from app.domain.enums import TradeIntakeStatus
from app.domain.schemas import TradeIntake

def validate_trade_intake_node(
    state: TradeIntakeState,
) -> dict:

    try:
        intake = TradeIntake.model_validate(
            state.get("incoming_trade", {})
        )

        trade = intake.to_trade_record()

        return {
            "trade_record": trade,
            "source_system": intake.source_system,
            "status": TradeIntakeStatus.VALIDATED.value,
            "errors": [],
            "missing_data": [],
            "current_step": "validate_trade_intake",
            "next_step": "retrieve_records",
        }

    except (ValidationError, ValueError, TypeError) as exc:
        return {
            "status": TradeIntakeStatus.FAILED.value,
            "errors": [str(exc)],
            "current_step": "validate_trade_intake",
            "next_step": "end",
        }