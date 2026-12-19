from datetime import date

from app.domain.schemas import (
    TradeRecord,
    ConfirmationRecord,
    SettlementInstruction,
)


class InMemoryTradeRepository:
    """
    Temporary repository for synthetic post-trade data.

    This will later be replaced by a PostgreSQL-backed
    repository implementation.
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

    def get_trade(self, trade_id: str):
        return self.trades.get(trade_id)

    def get_confirmation(self, trade_id: str):
        return self.confirmations.get(trade_id)

    def get_settlement_instruction(self, trade_id: str):
        return self.settlement_instructions.get(trade_id)