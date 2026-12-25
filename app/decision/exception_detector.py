import hashlib
import json

from app.domain.enums import (
    ExceptionPriority,
    ExceptionType,
    SettlementStatus,
)
from app.domain.models import ExceptionRecord
from app.domain.schemas import Discrepancy

class ExceptionDetector:
    """
    Detects post-trade exceptions by comparing retrieved records.

    This component does not use an LLM. Detection rules are
    deterministic and explainable.
    """

    @staticmethod
    def _compare(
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
            description=f"{field_name} mismatch detected.",
        )

    @staticmethod
    def _fingerprint(
        trade_id: str,
        exception_type: ExceptionType,
        evidence: list[Discrepancy],
    ) -> str:

        payload = {
            "trade_id": trade_id,
            "exception_type": exception_type.value,
            "evidence": [
                item.model_dump(mode="json")
                for item in evidence
            ],
        }

        encoded = json.dumps(
            payload,
            sort_keys=True,
        ).encode("utf-8")

        return hashlib.sha256(encoded).hexdigest()

    def detect(
        self,
        trade,
        confirmation,
        instruction,
        settlement_status,
    ) -> tuple[list[ExceptionRecord], list[str]]:

        exceptions = []
        missing_data = []

        # Scenario 1: Trade confirmation mismatch.
        if confirmation is None:
            missing_data.append(
                "Confirmation record not found."
            )
        else:
            confirmation_discrepancies = []

            fields = [
                "instrument",
                "quantity",
                "price",
                "currency",
                "settlement_date",
                "counterparty",
            ]

            for field in fields:
                discrepancy = self._compare(
                    field,
                    getattr(trade, field),
                    getattr(confirmation, field),
                )

                if discrepancy:
                    confirmation_discrepancies.append(
                        discrepancy
                    )

            if confirmation_discrepancies:
                exceptions.append(
                    self._create_exception(
                        trade.trade_id,
                        ExceptionType.TRADE_CONFIRMATION_MISMATCH,
                        ExceptionPriority.MEDIUM,
                        confirmation_discrepancies,
                    )
                )

        # Scenario 2: Settlement instruction mismatch.
        if instruction is None:
            missing_data.append(
                "Settlement instruction not found."
            )
        else:
            instruction_discrepancies = []

            fields = [
                "settlement_date",
                "quantity",
                "currency",
                "counterparty",
            ]

            for field in fields:
                discrepancy = self._compare(
                    field,
                    getattr(trade, field),
                    getattr(instruction, field),
                )

                if discrepancy:
                    instruction_discrepancies.append(
                        discrepancy
                    )

            if instruction_discrepancies:
                exceptions.append(
                    self._create_exception(
                        trade.trade_id,
                        ExceptionType.SETTLEMENT_INSTRUCTION_MISMATCH,
                        ExceptionPriority.HIGH,
                        instruction_discrepancies,
                    )
                )

        # Scenario 3: Explicit settlement failure.
        if settlement_status is None:
            missing_data.append(
                "Settlement status record not found."
            )
        elif settlement_status.status == SettlementStatus.FAILED:
            evidence = [
                Discrepancy(
                    field_name="settlement_status",
                    internal_value="expected_settlement",
                    external_value=SettlementStatus.FAILED.value,
                    description="Settlement has failed.",
                )
            ]

            exceptions.append(
                self._create_exception(
                    trade.trade_id,
                    ExceptionType.SETTLEMENT_FAILURE,
                    ExceptionPriority.CRITICAL,
                    evidence,
                )
            )

        return exceptions, missing_data

    def _create_exception(
        self,
        trade_id,
        exception_type,
        priority,
        evidence,
    ) -> ExceptionRecord:

        summary = ", ".join(
            item.field_name for item in evidence
        )

        description = (
            f"{exception_type.value}: detected differences in "
            f"{summary}."
        )

        return ExceptionRecord(
            trade_id=trade_id,
            category=exception_type,
            priority=priority,
            description=description,
            evidence=evidence,
            fingerprint=self._fingerprint(
                trade_id,
                exception_type,
                evidence,
            ),
        )