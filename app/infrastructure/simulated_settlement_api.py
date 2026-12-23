from datetime import date

from app.domain.enums import ActionType


class SimulatedSettlementAPI:
    """
    Simulates external post-trade operational systems.

    No real settlement instruction or financial transaction
    is sent to an external institution.
    """

    def __init__(self, trade_repository):
        self.trade_repository = trade_repository
        self._processed_keys = {}

    def execute(
        self,
        proposal,
        idempotency_key: str,
    ) -> dict[str, str]:

        if idempotency_key in self._processed_keys:
            return self._processed_keys[idempotency_key]

        if proposal.action_type == ActionType.UPDATE_SETTLEMENT_INSTRUCTION:
            instruction = (
                self.trade_repository.get_settlement_instruction(
                    proposal.trade_id
                )
            )

            if instruction is None:
                raise ValueError(
                    "Settlement instruction not found."
                )

            new_date = date.fromisoformat(
                proposal.changes["settlement_date"]
            )

            instruction.settlement_date = new_date

            response = {
                "status": "accepted",
                "trade_id": proposal.trade_id,
                "settlement_date": new_date.isoformat(),
            }

        elif proposal.action_type == ActionType.REQUEST_COUNTERPARTY_CONFIRMATION:
            response = {
                "status": "queued",
                "trade_id": proposal.trade_id,
                "request_type": "counterparty_confirmation",
            }

        elif proposal.action_type == ActionType.ESCALATE_TO_OPERATIONS:
            response = {
                "status": "queued",
                "trade_id": proposal.trade_id,
                "request_type": "operations_escalation",
            }

        else:
            raise ValueError(
                f"Unsupported action: {proposal.action_type}"
            )

        self._processed_keys[idempotency_key] = response

        return response

    def verify(self, proposal, response) -> tuple[bool, str]:

        if response.get("status") not in {"accepted", "queued"}:
            return False, "Simulated system did not accept the action."

        if proposal.action_type == ActionType.UPDATE_SETTLEMENT_INSTRUCTION:
            instruction = (
                self.trade_repository.get_settlement_instruction(
                    proposal.trade_id
                )
            )

            expected_date = proposal.changes["settlement_date"]

            if (
                instruction is None
                or instruction.settlement_date.isoformat() != expected_date
            ):
                return False, "Settlement instruction verification failed."

            return True, "Settlement instruction update verified."

        return True, "Simulated request successfully queued."