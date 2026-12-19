
import logging
from datetime import datetime, timezone
from uuid import UUID, uuid4

from app.agent.graph import (
    WorkflowNodeError,
    build_investigation_graph,
)
from app.core.config import get_settings
from app.core.execution_context import ExecutionContextFactory
from app.domain.enums import (
    ExceptionType,
    ExecutionStatus,
    InvestigationStatus,
)
from app.domain.models import AgentRun, ExceptionRecord
from app.infrastructure.checkpointing import SQLiteCheckpointStore
from app.infrastructure.repositories.run_repository import (
    SQLiteRunRepository,
)
from app.infrastructure.repositories.trade_repository import (
    InMemoryTradeRepository,
)

from app.agent.investigation_agent import (
    build_openai_investigation_agent,
)

from app.agent.graph import (
    WorkflowNodeError,
    build_investigation_graph,
)


logger = logging.getLogger(__name__)


class WorkflowExecutionError(RuntimeError):
    """
    Raised when graph execution fails after recording the failed run.
    """

    def __init__(
        self,
        run_id: UUID,
        message: str,
        failed_node: str | None = None,
    ) -> None:
        super().__init__(message)

        self.run_id = run_id
        self.failed_node = failed_node


class InvestigationCoordinator:
    """
    Owns execution lifecycle and infrastructure.

    LangGraph owns node execution and conditional routing.
    """

    _FINAL_STATUS_MAP = {
    InvestigationStatus.FAILED: ExecutionStatus.FAILED,
    InvestigationStatus.MISSING_DATA: ExecutionStatus.WAITING_FOR_DATA,
    InvestigationStatus.INVESTIGATION_REQUIRED:
        ExecutionStatus.INVESTIGATION_REQUIRED,
    InvestigationStatus.NO_DISCREPANCY: ExecutionStatus.COMPLETED,
}   

    def __init__(
        self,
        trade_repository=None,
        run_repository: SQLiteRunRepository | None = None,
        checkpoint_store: SQLiteCheckpointStore | None = None,
        database_path: str | None = None,
    ) -> None:
        settings = get_settings()

        self.database_path = (
            database_path or settings.database_path
        )

        self.trade_repository = (
            trade_repository or InMemoryTradeRepository()
        )

        self.run_repository = (
            run_repository
            or SQLiteRunRepository(self.database_path)
        )

        self._owns_checkpoint_store = checkpoint_store is None

        self.checkpoint_store = (
            checkpoint_store
            or SQLiteCheckpointStore(self.database_path)
        )

        
        # Phase 4A: Construct the LLM investigation agent
        # only when an OpenAI API key is configured.

        investigation_agent = None

        if settings.openai_api_key:
            investigation_agent = build_openai_investigation_agent(
                api_key=settings.openai_api_key,
                model_name=settings.openai_model,
                temperature=settings.openai_temperature,
                timeout_seconds=settings.openai_timeout_seconds,
            )

        # Inject the agent into the existing LangGraph workflow.
        self.graph = build_investigation_graph(
            repository=self.trade_repository,
            checkpointer=self.checkpoint_store.checkpointer,
            investigation_agent=investigation_agent,
        )


    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)

    @classmethod
    def _execution_status(
        cls,
        state: dict,
    ) -> ExecutionStatus:
        investigation_status = state.get("status")

        try:
            return cls._FINAL_STATUS_MAP[investigation_status]

        except KeyError as exc:
            raise ValueError(
                "Graph ended with an unmapped investigation status: "
                f"{investigation_status!r}"
            ) from exc

    def _save_lifecycle(
        self,
        run: AgentRun,
        status: ExecutionStatus,
        *,
        error_message: str | None = None,
        failed_node: str | None = None,
        execution_finished: bool = False,
    ) -> AgentRun:
        now = self._now()

        updated = run.model_copy(
            update={
                "status": status,
                "updated_at": now,
                "started_at": run.started_at or now,
                "completed_at": (
                    now if execution_finished else None
                ),
                "error_message": error_message,
                "failed_node": failed_node,
            }
        )

        return self.run_repository.save(updated)

    @staticmethod
    def _graph_config(run: AgentRun) -> dict:
        return {
            "configurable": {
                "thread_id": str(run.run_id),
            },
            "metadata": {
                "run_id": str(run.run_id),
                "correlation_id": str(run.correlation_id),
            },
        }

    @staticmethod
    def _build_initial_state(
        context,
        source_system: str,
    ) -> dict:
        return {
            "run_id": str(context.run.run_id),
            "correlation_id": str(context.run.correlation_id),
            "exception_id": str(context.exception.exception_id),
            "exception_type": ExceptionType(
                context.exception.category.value
            ),
            "trade_id": context.exception.trade_id,
            "description": context.exception.description,
            "source_system": source_system,
            "status": InvestigationStatus.RECEIVED,
            "errors": [],
            "discrepancies": [],
            "current_step": "created",
        }

    def _record_failure(
        self,
        run: AgentRun,
        exc: Exception,
    ) -> WorkflowExecutionError:
        failed_node = (
            exc.node_name
            if isinstance(exc, WorkflowNodeError)
            else None
        )

        original_error = (
            exc.original_error
            if isinstance(exc, WorkflowNodeError)
            else exc
        )

        message = (
            f"{type(original_error).__name__}: {original_error}"
        )

        self._save_lifecycle(
            run,
            ExecutionStatus.FAILED,
            error_message=message,
            failed_node=failed_node,
            execution_finished=True,
        )

        logger.exception(
            "Investigation workflow execution failed",
            extra={
                "run_id": str(run.run_id),
                "correlation_id": str(run.correlation_id),
                "failed_node": failed_node,
            },
        )

        return WorkflowExecutionError(
            run.run_id,
            message,
            failed_node,
        )

    def execute(
        self,
        exception: ExceptionRecord,
        correlation_id: UUID | None = None,
        source_system: str = "INTERNAL_POST_TRADE_SYSTEM",
    ) -> dict:
        """
        Creates a new execution and invokes the investigation graph.
        """

        run = AgentRun(
            correlation_id=correlation_id or uuid4(),
            exception_id=exception.exception_id,
        )

        # Step 1: Persist the run before starting graph execution.
        self.run_repository.create(run)

        # Step 2: Mark the run as running.
        run = self._save_lifecycle(
            run,
            ExecutionStatus.RUNNING,
        )

        # Step 3: Build execution context and graph input.
        context = ExecutionContextFactory.create(
            run,
            exception,
        )

        initial_state = self._build_initial_state(
            context,
            source_system,
        )

        # Step 4: Invoke LangGraph.
        try:
            result = self.graph.invoke(
                initial_state,
                config=self._graph_config(run),
            )

            # Step 5: Translate business status to execution status.
            final_status = self._execution_status(result)

            # Step 6: Persist final execution outcome.
            run = self._save_lifecycle(
                run,
                final_status,
                error_message=(
                    "; ".join(result.get("errors", []))
                    if final_status == ExecutionStatus.FAILED
                    else None
                ),
                failed_node=result.get("failed_node"),
                execution_finished=True,
            )

            logger.info(
                "Investigation workflow execution finished",
                extra={
                    "run_id": str(run.run_id),
                    "correlation_id": str(run.correlation_id),
                    "status": run.status.value,
                },
            )

            return {
                "run": run,
                "state": result,
            }

        except Exception as exc:
            workflow_error = self._record_failure(
                run,
                exc,
            )

            raise workflow_error from exc

    def resume(
        self,
        run_id: UUID | str,
    ) -> dict:
        """
        Resumes pending graph work from the latest checkpoint.
        """

        run = self.run_repository.get(run_id)

        if run is None:
            raise KeyError(
                f"Run not found: {run_id}"
            )

        resumable_statuses = {
            ExecutionStatus.FAILED,
            ExecutionStatus.RUNNING,
        }

        if run.status not in resumable_statuses:
            raise ValueError(
                f"Run {run.run_id} cannot be resumed "
                f"from status {run.status.value}"
            )

        run = self._save_lifecycle(
            run,
            ExecutionStatus.RUNNING,
        )

        try:
            # None tells LangGraph to continue from saved graph state.
            result = self.graph.invoke(
                None,
                config=self._graph_config(run),
            )

            final_status = self._execution_status(result)

            run = self._save_lifecycle(
                run,
                final_status,
                error_message=(
                    "; ".join(result.get("errors", []))
                    if final_status == ExecutionStatus.FAILED
                    else None
                ),
                failed_node=result.get("failed_node"),
                execution_finished=True,
            )

            return {
                "run": run,
                "state": result,
            }

        except Exception as exc:
            workflow_error = self._record_failure(
                run,
                exc,
            )

            raise workflow_error from exc

    def get_run(
        self,
        run_id: UUID | str,
    ) -> AgentRun | None:
        return self.run_repository.get(run_id)

    def close(self) -> None:
        """
        Close resources owned by this coordinator.
        """

        if self._owns_checkpoint_store:
            self.checkpoint_store.close()
