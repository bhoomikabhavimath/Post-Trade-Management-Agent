from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.domain.models import AgentRun, ExceptionRecord


class ExecutionContext(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run: AgentRun
    exception: ExceptionRecord
    metadata: dict[str, str] = Field(default_factory=dict)


class ExecutionContextFactory:

    @staticmethod
    def create(
        run: AgentRun,
        exception: ExceptionRecord,
    ) -> ExecutionContext:

        return ExecutionContext(
            run=run,
            exception=exception,
            metadata={
                "trade_id": exception.trade_id,
                "exception_category": exception.category.value,
                "priority": exception.priority.value,
            },
        )