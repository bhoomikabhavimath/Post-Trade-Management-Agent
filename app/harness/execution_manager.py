import logging
import time

from datetime import datetime, timezone
from typing import Callable
from uuid import UUID

from app.core.execution_context import AgentInvocationContext

from app.domain.enums import AgentExecutionStatus
from app.domain.models import AgentExecutionRecord

from app.harness.agent_registry import AgentRegistry

from app.infrastructure.repositories.agent_execution_repository import (
    SQLiteAgentExecutionRepository,
)


logger = logging.getLogger(__name__)


class AgentExecutionError(RuntimeError):
    pass


class AgentExecutionTimeout(AgentExecutionError):
    pass


class AgentExecutionManager:
    """
    Executes registered agents under controlled limits.

    Responsibilities:
    - Agent lookup.
    - Execution lifecycle.
    - Attempt limits.
    - Retry handling.
    - Execution deadline checks.
    - Persistent execution records.
    """

    def __init__(
        self,
        *,
        registry: AgentRegistry,
        repository: SQLiteAgentExecutionRepository,
        max_attempts: int = 2,
        timeout_seconds: float = 65.0,
        retry_backoff_seconds: float = 0.25,
        retryable_exceptions: tuple[type[Exception], ...] = (
            TimeoutError,
            ConnectionError,
        ),
    ) -> None:

        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1.")

        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive.")

        if retry_backoff_seconds < 0:
            raise ValueError(
                "retry_backoff_seconds cannot be negative."
            )

        self.registry = registry
        self.repository = repository

        self.max_attempts = max_attempts
        self.timeout_seconds = timeout_seconds
        self.retry_backoff_seconds = retry_backoff_seconds

        self.retryable_exceptions = retryable_exceptions

    @staticmethod
    def _now():
        return datetime.now(timezone.utc)

    def _create_record(
        self,
        context: AgentInvocationContext,
        agent_name: str,
        attempt: int,
    ) -> AgentExecutionRecord:

        record = AgentExecutionRecord(
            run_id=context.run_id,
            correlation_id=context.correlation_id,
            exception_id=context.exception_id,
            agent_name=agent_name,
            attempt=attempt,
            status=AgentExecutionStatus.RUNNING,
        )

        self.repository.create(record)

        return record

    def _finish_record(
        self,
        record: AgentExecutionRecord,
        *,
        status: AgentExecutionStatus,
        started_monotonic: float,
        error: Exception | None = None,
    ) -> AgentExecutionRecord:

        completed_at = self._now()

        duration_ms = max(
            0,
            int(
                (time.monotonic() - started_monotonic)
                * 1000
            ),
        )

        updated = record.model_copy(
            update={
                "status": status,
                "completed_at": completed_at,
                "duration_ms": duration_ms,
                "error_type": (
                    type(error).__name__
                    if error
                    else None
                ),
                "error_message": (
                    str(error)[:1000]
                    if error
                    else None
                ),
            }
        )

        self.repository.save(updated)

        return updated

    def execute(
        self,
        *,
        agent_name: str,
        context: AgentInvocationContext,
        operation: Callable,
    ):
        """
        Execute an operation against a registered agent.

        operation receives:
            (agent_instance, invocation_context)

        The operation must be safe to retry. In particular,
        agent reasoning must not perform external side effects.
        """

        definition = self.registry.get(agent_name)

        deadline = (
            time.monotonic() + self.timeout_seconds
        )

        last_error = None

        for attempt in range(1, self.max_attempts + 1):

            if time.monotonic() >= deadline:
                raise AgentExecutionTimeout(
                    f"Execution deadline exceeded for "
                    f"agent '{agent_name}'."
                )

            record = self._create_record(
                context,
                definition.name,
                attempt,
            )

            started_monotonic = time.monotonic()

            try:

                result = operation(
                    definition.agent,
                    context,
                )

                elapsed = (
                    time.monotonic() - started_monotonic
                )

                if time.monotonic() > deadline:
                    timeout_error = AgentExecutionTimeout(
                        f"Agent '{agent_name}' exceeded its "
                        f"{self.timeout_seconds}s execution budget."
                    )

                    self._finish_record(
                        record,
                        status=AgentExecutionStatus.TIMED_OUT,
                        started_monotonic=started_monotonic,
                        error=timeout_error,
                    )

                    raise timeout_error

                self._finish_record(
                    record,
                    status=AgentExecutionStatus.SUCCEEDED,
                    started_monotonic=started_monotonic,
                )

                logger.info(
                    "Agent execution succeeded",
                    extra={
                        "run_id": str(context.run_id),
                        "correlation_id": str(
                            context.correlation_id
                        ),
                        "agent_name": definition.name,
                        "attempt": attempt,
                        "duration_ms": int(elapsed * 1000),
                    },
                )

                return result

            except Exception as exc:

                last_error = exc

                is_timeout = isinstance(
                    exc,
                    AgentExecutionTimeout,
                )

                self._finish_record(
                    record,
                    status=(
                        AgentExecutionStatus.TIMED_OUT
                        if is_timeout
                        else AgentExecutionStatus.FAILED
                    ),
                    started_monotonic=started_monotonic,
                    error=exc,
                )

                retryable = isinstance(
                    exc,
                    self.retryable_exceptions,
                )

                has_attempts_left = (
                    attempt < self.max_attempts
                )

                has_time_left = (
                    time.monotonic() < deadline
                )

                if not (
                    retryable
                    and has_attempts_left
                    and has_time_left
                ):
                    raise

                delay = (
                    self.retry_backoff_seconds
                    * (2 ** (attempt - 1))
                )

                remaining = (
                    deadline - time.monotonic()
                )

                if remaining <= 0:
                    raise AgentExecutionTimeout(
                        f"Execution deadline exceeded for "
                        f"agent '{agent_name}'."
                    ) from exc

                time.sleep(min(delay, remaining))

        raise AgentExecutionError(
            f"Agent '{agent_name}' failed after "
            f"{self.max_attempts} attempts."
        ) from last_error