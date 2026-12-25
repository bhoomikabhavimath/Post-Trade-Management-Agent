from datetime import date

from app.domain.enums import SettlementStatus
from app.domain.schemas import (
    TradeRecord,
    ConfirmationRecord,
    SettlementInstruction,
    SettlementStatusRecord,
)

class InMemoryTradeRepository:
    """
    Repository for synthetic post-trade records.

    The repository abstraction allows this implementation to be
    replaced by a database-backed implementation later.
    """

    def __init__(self):
        self.trades = {
            "TRD001": TradeRecord(
                trade_id="TRD001",
                instrument="GOVERNMENT_BOND",
                quantity=100,
                price=98.5,
                currency="INR",
                trade_date=date(2026, 12, 9),
                settlement_date=date(2026, 12, 11),
                counterparty="BANK_A",
            )
        }

        self.confirmations = {
            "TRD001": ConfirmationRecord(
                confirmation_id="CONF001",
                trade_id="TRD001",
                instrument="GOVERNMENT_BOND",
                quantity=100,
                price=98.5,
                currency="INR",
                settlement_date=date(2026, 12, 11),
                counterparty="BANK_A",
            )
        }

        self.settlement_instructions = {
            "TRD001": SettlementInstruction(
                instruction_id="SSI001",
                trade_id="TRD001",
                settlement_date=date(2026, 12, 12),
                quantity=100,
                currency="INR",
                counterparty="BANK_A",
            )
        }

        self.settlement_statuses = {
            "TRD001": SettlementStatusRecord(
                trade_id="TRD001",
                status=SettlementStatus.SETTLED,
                reference="SETTLEMENT-TRD001",
            )
        }

    def save_trade(self, trade: TradeRecord) -> TradeRecord:
        self.trades[trade.trade_id] = trade
        return trade

    def get_trade(self, trade_id: str):
        return self.trades.get(trade_id)

    def get_confirmation(self, trade_id: str):
        return self.confirmations.get(trade_id)

    def get_settlement_instruction(self, trade_id: str):
        return self.settlement_instructions.get(trade_id)

    def get_settlement_status(self, trade_id: str):
        return self.settlement_statuses.get(trade_id)

    def save_confirmation(
        self,
        confirmation: ConfirmationRecord,
    ):
        self.confirmations[confirmation.trade_id] = confirmation

    def save_settlement_instruction(
        self,
        instruction: SettlementInstruction,
    ):
        self.settlement_instructions[instruction.trade_id] = instruction

    def save_settlement_status(
        self,
        settlement_status: SettlementStatusRecord,
    ):
        self.settlement_statuses[
            settlement_status.trade_id
        ] = settlement_status