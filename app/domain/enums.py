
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

class ActionType(str, Enum):
    UPDATE_SETTLEMENT_INSTRUCTION = "update_settlement_instruction"
    REQUEST_COUNTERPARTY_CONFIRMATION = "request_counterparty_confirmation"
    ESCALATE_TO_OPERATIONS = "escalate_to_operations"


class ActionStatus(str, Enum):
    PROPOSED = "proposed"
    POLICY_REJECTED = "policy_rejected"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXECUTING = "executing"
    EXECUTED = "executed"
    VERIFIED = "verified"
    FAILED = "failed"


class ApprovalDecision(str, Enum):
    APPROVED = "approved"
    REJECTED = "rejected"


class PolicyDecision(str, Enum):
    ALLOWED = "allowed"
    BLOCKED = "blocked"