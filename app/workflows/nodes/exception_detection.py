from app.agent.trade_intake_state import TradeIntakeState
from app.domain.enums import TradeIntakeStatus

def build_exception_detection_node(
    detector,
    exception_repository,
):

    def detect_exceptions(
        state: TradeIntakeState,
    ) -> dict:

        trade = state["trade_record"]

        exceptions, missing_data = detector.detect(
            trade=trade,
            confirmation=state.get("confirmation_record"),
            instruction=state.get("settlement_instruction"),
            settlement_status=state.get("settlement_status"),
        )

        if exceptions:
            exceptions = exception_repository.save_many(exceptions)

            return {
                "detected_exceptions": exceptions,
                "missing_data": missing_data,
                "status": (
                    TradeIntakeStatus.EXCEPTIONS_DETECTED.value
                ),
                "current_step": "detect_exceptions",
                "next_step": "agent_harness_pending",
            }

        if missing_data:
            return {
                "detected_exceptions": [],
                "missing_data": missing_data,
                "status": TradeIntakeStatus.MISSING_DATA.value,
                "current_step": "detect_exceptions",
                "next_step": "end",
            }

        return {
            "detected_exceptions": [],
            "missing_data": [],
            "status": TradeIntakeStatus.NO_EXCEPTION.value,
            "current_step": "detect_exceptions",
            "next_step": "end",
        }

    return detect_exceptions