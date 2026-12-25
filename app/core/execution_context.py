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

class AgentInvocationContext(BaseModel):
    """
    Context supplied to an individual agent invocation.

    Contains identifiers and business context, not unrestricted
    access to application services or database connections.
    """

    model_config = ConfigDict(extra="forbid")

    run_id: UUID
    correlation_id: UUID
    exception_id: UUID

    trade_id: str

    metadata: dict[str, str] = Field(default_factory=dict)