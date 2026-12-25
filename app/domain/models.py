
from datetime import datetime, timezone
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from app.domain.schemas import Discrepancy
from app.domain.enums import (
    ExceptionType,
    ExceptionPriority,
    ExecutionStatus,
    AgentExecutionStatus
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ExceptionRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    exception_id: UUID = Field(default_factory=uuid4)

    trade_id: str = Field(
        min_length=1,
        max_length=100,
    )

    category: ExceptionType

    priority: ExceptionPriority = ExceptionPriority.MEDIUM

    description: str = Field(
        min_length=5,
        max_length=1000,
    )

    evidence: list[Discrepancy] = Field(
        default_factory=list,
    )

    fingerprint: str = Field(
        default_factory=lambda: str(uuid4()),
    )


class AgentRun(BaseModel):
    """
    Operational record representing one execution of the workflow.
    """

    model_config = ConfigDict(extra="forbid")

    run_id: UUID = Field(default_factory=uuid4)
    correlation_id: UUID = Field(default_factory=uuid4)
    exception_id: UUID

    status: ExecutionStatus = ExecutionStatus.CREATED

    created_at: datetime = Field(default_factory=utc_now)
    started_at: datetime | None = None
    updated_at: datetime = Field(default_factory=utc_now)
    completed_at: datetime | None = None

    error_message: str | None = None
    failed_node: str | None = None

class AgentExecutionRecord(BaseModel):
    """
    Operational record for one attempt to execute an agent.

    A single workflow run can contain multiple agent executions.
    Each retry is recorded as a separate attempt.
    """

    model_config = ConfigDict(extra="forbid")

    execution_id: UUID = Field(default_factory=uuid4)

    run_id: UUID
    correlation_id: UUID
    exception_id: UUID

    agent_name: str = Field(min_length=1, max_length=100)

    attempt: int = Field(ge=1)

    status: AgentExecutionStatus = AgentExecutionStatus.REGISTERED

    started_at: datetime = Field(default_factory=utc_now)
    completed_at: datetime | None = None

    duration_ms: int | None = Field(default=None, ge=0)

    error_type: str | None = None
    error_message: str | None = None