from datetime import datetime, timezone
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from app.domain.enums import (
    ActionStatus,
    ActionType,
    ApprovalDecision,
    PolicyDecision,
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class PolicyReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    policy_id: str
    document_name: str
    section: str
    version: str


class ActionProposal(BaseModel):
    """
    A proposed operational action. It is not executable
    until policy validation and human approval succeed.
    """

    model_config = ConfigDict(extra="forbid")

    action_id: UUID = Field(default_factory=uuid4)
    run_id: str
    exception_id: str
    trade_id: str

    action_type: ActionType
    target_system: str

    changes: dict[str, str] = Field(default_factory=dict)
    rationale: str = Field(min_length=10)
    evidence_refs: list[str] = Field(default_factory=list)
    policy_refs: list[PolicyReference] = Field(default_factory=list)

    idempotency_key: str
    status: ActionStatus = ActionStatus.PROPOSED
    created_at: datetime = Field(default_factory=utc_now)


class PolicyValidationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: PolicyDecision
    reasons: list[str] = Field(default_factory=list)
    policy_refs: list[PolicyReference] = Field(default_factory=list)
    validated_at: datetime = Field(default_factory=utc_now)


class ApprovalRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approval_id: UUID = Field(default_factory=uuid4)
    action_id: UUID
    decision: ApprovalDecision

    approver_id: str = Field(min_length=1)
    comments: str | None = None
    decided_at: datetime = Field(default_factory=utc_now)


class ExecutionRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    execution_id: UUID = Field(default_factory=uuid4)
    action_id: UUID
    idempotency_key: str

    status: ActionStatus
    target_system: str
    request_payload: dict[str, str] = Field(default_factory=dict)
    response_payload: dict[str, str] = Field(default_factory=dict)

    executed_at: datetime = Field(default_factory=utc_now)
    verified: bool = False
    verification_message: str | None = None