from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.domain.enums import (
    ExceptionCategory,
    ExceptionPriority,
    ExecutionStatus,
)


class CreateRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trade_id: str = Field(min_length=1, max_length=100)
    category: ExceptionCategory
    priority: ExceptionPriority
    description: str = Field(min_length=5, max_length=1000)


class RunResponse(BaseModel):
    run_id: UUID
    correlation_id: UUID
    exception_id: UUID
    status: ExecutionStatus
    created_at: str