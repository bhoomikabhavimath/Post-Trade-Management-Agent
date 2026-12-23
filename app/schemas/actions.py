from pydantic import BaseModel, ConfigDict, Field

from app.domain.enums import ExceptionPriority, ExceptionType


class CreateExceptionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trade_id: str = Field(min_length=1, max_length=100)
    category: ExceptionType
    priority: ExceptionPriority = ExceptionPriority.MEDIUM
    description: str = Field(min_length=5, max_length=1000)


class ActionDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    comments: str | None = Field(
        default=None,
        max_length=1000,
    )