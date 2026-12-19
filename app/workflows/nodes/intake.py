from pydantic import ValidationError

from app.agent.state import InvestigationState
from app.domain.enums import InvestigationStatus
from app.domain.schemas import ExceptionIntake


def validate_intake_node(
    state: InvestigationState,
) -> dict:

    try:
        intake = ExceptionIntake(
            exception_id=state.get("exception_id"),
            exception_type=state.get("exception_type"),
            trade_id=state.get("trade_id"),
            source_system=state.get("source_system", "UNKNOWN"),
            description=state.get("description"),
        )

        return {
            "exception_id": intake.exception_id,
            "exception_type": intake.exception_type,
            "trade_id": intake.trade_id,
            "description": intake.description,
            "status": InvestigationStatus.VALIDATED,
            "errors": [],
            "next_step": "retrieve_records",
        }

    except (ValidationError, ValueError, TypeError) as exc:

        return {
            "status": InvestigationStatus.FAILED,
            "errors": [str(exc)],
            "next_step": "end",
        }