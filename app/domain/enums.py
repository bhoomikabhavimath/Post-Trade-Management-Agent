
from enum import Enum


class ExceptionType(str, Enum):
    TRADE_CONFIRMATION_MISMATCH = "trade_confirmation_mismatch"
    SETTLEMENT_INSTRUCTION_MISMATCH = "settlement_instruction_mismatch"
    SETTLEMENT_FAILURE = "settlement_failure"


class InvestigationStatus(str, Enum):
    RECEIVED = "received"
    VALIDATED = "validated"
    INVESTIGATING = "investigating"
    INVESTIGATION_REQUIRED = "investigation_required"
    MISSING_DATA = "missing_data"
    NO_DISCREPANCY = "no_discrepancy"
    FAILED = "failed"

class ExceptionPriority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ExecutionStatus(str, Enum):
    CREATED = "created"
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    WAITING_FOR_DATA = "waiting_for_data"
    WAITING_FOR_APPROVAL = "waiting_for_approval"
    ESCALATED = "escalated"
    INVESTIGATION_REQUIRED = "investigation_required"