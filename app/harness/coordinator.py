import logging
from datetime import datetime, timezone
from uuid import UUID, uuid4

from app.agent.graph import (
    WorkflowNodeError,
    build_investigation_graph,
)
from app.agent.investigation_agent import (
    build_openai_investigation_agent,
)
from app.core.config import get_settings
from app.core.execution_context import ExecutionContextFactory
from app.decision.action_planner import ActionPlanner
from app.decision.policy_engine import PolicyEngine
from app.domain.enums import (
    ActionStatus,
    ApprovalDecision,
    ExceptionType,
    ExecutionStatus,
    InvestigationStatus,
)
from app.domain.models import AgentRun, ExceptionRecord
from app.infrastructure.checkpointing import SQLiteCheckpointStore
from app.infrastructure.repositories.action_repository import (
    SQLiteActionRepository,
)
from app.infrastructure.repositories.run_repository import (
    SQLiteRunRepository,
)
from app.infrastructure.repositories.trade_repository import (
    InMemoryTradeRepository,
)
from app.infrastructure.simulated_settlement_api import (
    SimulatedSettlementAPI,
)
from app.rag.retriever import PolicyRetriever
from app.services.approval_service import ApprovalService
from app.services.execution_service import ExecutionService

from app.agent.trade_intake_graph import (
    build_trade_intake_graph,
)
from app.decision.exception_detector import ExceptionDetector
from app.infrastructure.repositories.exception_repository import (
    SQLiteExceptionRepository,
)
from app.domain.schemas import TradeIntake

from app.harness.agent_registry import AgentRegistry
from app.harness.execution_manager import AgentExecutionManager

from app.infrastructure.repositories.agent_execution_repository import (
    SQLiteAgentExecutionRepository,
)


logger = logging.getLogger(__name__)


class WorkflowExecutionError(RuntimeError):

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
        run_repository=None,
        checkpoint_store=None,
        database_path=None,
        policy_retriever=None,
        action_repository=None,
        authorized_approvers=None,
        enable_part_b: bool | None = None,
    ) -> None:

        settings = get_settings()

        part_b_enabled = (
        settings.enable_part_b
        if enable_part_b is None
        else enable_part_b
    )

        self.policy_retriever = None

        if part_b_enabled:
            if not settings.openai_api_key:
                raise RuntimeError(
                    "OPENAI_API_KEY is required to enable Part B."
                )

            self.policy_retriever = PolicyRetriever()

        self.database_path = (
            database_path or settings.database_path
        )

        self.trade_repository = (
            trade_repository or InMemoryTradeRepository()
        )
        self.exception_repository = SQLiteExceptionRepository(
        self.database_path)

        self.exception_detector = ExceptionDetector()

        self.trade_intake_graph = build_trade_intake_graph(
            trade_repository=self.trade_repository,
            exception_repository=self.exception_repository,
            exception_detector=self.exception_detector,
        )

        self.run_repository = (
            run_repository
            or SQLiteRunRepository(self.database_path)
        )

        self.action_repository = (
            action_repository
            or SQLiteActionRepository(self.database_path)
        )

        self._owns_checkpoint_store = checkpoint_store is None

        self.checkpoint_store = (
            checkpoint_store
            or SQLiteCheckpointStore(self.database_path)
        )

        # Part A: construct the investigation agent when configured.
        investigation_agent = None

                # Stage 2: Register available agents.

        self.agent_registry = AgentRegistry()

        self.agent_execution_repository = (
            SQLiteAgentExecutionRepository(
                self.database_path
            )
        )

        self.execution_manager = AgentExecutionManager(
            registry=self.agent_registry,
            repository=self.agent_execution_repository,
            max_attempts=settings.agent_max_attempts,
            timeout_seconds=settings.agent_timeout_seconds,
            retry_backoff_seconds=(
                settings.agent_retry_backoff_seconds
            ),
        )

        if investigation_agent is not None:
            self.agent_registry.register(
                name="investigation",
                agent=investigation_agent,
                description=(
                    "Investigates detected post-trade exceptions "
                    "using available business evidence."
                ),
                capabilities=(
                    "evidence_analysis",
                    "root_cause_analysis",
                    "recommendation_generation",
                ),
            )

        if settings.openai_api_key:
            investigation_agent = build_openai_investigation_agent(
                api_key=settings.openai_api_key,
                model_name=settings.openai_model,
                temperature=settings.openai_temperature,
                timeout_seconds=settings.openai_timeout_seconds,
            )

        # Part B: configure policy retrieval.
        self.policy_retriever = policy_retriever

        if (
            self.policy_retriever is None
            and settings.openai_api_key
        ):
            self.policy_retriever = PolicyRetriever()

        self.action_planner = ActionPlanner()
        self.policy_engine = PolicyEngine()

        configured_approvers = (
            authorized_approvers
            if authorized_approvers is not None
            else {
                item.strip()
                for item in settings.authorized_approver_ids.split(",")
                if item.strip()
            }
        )

        self.approval_service = ApprovalService(
            repository=self.action_repository,
            authorised_approvers=set(configured_approvers),
        )

        self.simulated_api = SimulatedSettlementAPI(
            self.trade_repository
        )

        self.execution_service = ExecutionService(
            repository=self.action_repository,
            simulated_api=self.simulated_api,
        )

        self.graph = build_investigation_graph(
            repository=self.trade_repository,
            checkpointer=self.checkpoint_store.checkpointer,
            investigation_agent=investigation_agent,
            policy_retriever=self.policy_retriever,
            action_planner=self.action_planner,
            policy_engine=self.policy_engine,
            action_repository=self.action_repository,
            execution_manager=self.execution_manager,
        )

    def intake_trade(
        self,
        trade: TradeIntake,
            ) -> dict:

            initial_state = {
            "incoming_trade": trade.model_dump(mode="json"),
            "source_system": trade.source_system,
            "errors": [],
            "missing_data": [],
            "detected_exceptions": [],
            "status": "received",
            "current_step": "created",
        }

            return self.trade_intake_graph.invoke(
            initial_state
        )

    @staticmethod
    def _now():
        return datetime.now(timezone.utc)

    @classmethod
    def _execution_status(cls, state: dict) -> ExecutionStatus:

        action_status = state.get("action_status")

        action_status = getattr(
            action_status,
            "value",
            action_status,
        )

        action_status_map = {
            ActionStatus.PENDING_APPROVAL.value:
                ExecutionStatus.WAITING_FOR_APPROVAL,
            ActionStatus.POLICY_REJECTED.value:
                ExecutionStatus.ESCALATED,
            ActionStatus.REJECTED.value:
                ExecutionStatus.ESCALATED,
            ActionStatus.FAILED.value:
                ExecutionStatus.FAILED,
            ActionStatus.VERIFIED.value:
                ExecutionStatus.COMPLETED,
        }

        if action_status in action_status_map:
            return action_status_map[action_status]

        investigation_status = state.get("status")

        try:
            return cls._FINAL_STATUS_MAP[investigation_status]
        except KeyError as exc:
            raise ValueError(
                "Graph ended with an unmapped status: "
                f"{investigation_status!r}"
            ) from exc

    def _save_lifecycle(
        self,
        run: AgentRun,
        status: ExecutionStatus,
        *,
        error_message=None,
        failed_node=None,
        execution_finished=False,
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

            "agent_context": {
                "run_id": str(context.run.run_id),
                "correlation_id": str(context.run.correlation_id),
                "exception_id": str(
                    context.exception.exception_id
                ),
                "trade_id": context.exception.trade_id,
                "metadata": {
                    "exception_category": (
                        context.exception.category.value
                    ),
                    "priority": (
                        context.exception.priority.value
                    ),
                    "source_system": source_system,
                },
            },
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

        run = AgentRun(
            correlation_id=correlation_id or uuid4(),
            exception_id=exception.exception_id,
        )

        self.run_repository.create(run)

        run = self._save_lifecycle(
            run,
            ExecutionStatus.RUNNING,
        )

        context = ExecutionContextFactory.create(
            run,
            exception,
        )

        initial_state = self._build_initial_state(
            context,
            source_system,
        )

        try:
            result = self.graph.invoke(
                initial_state,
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
                execution_finished=(
                    final_status
                    != ExecutionStatus.WAITING_FOR_APPROVAL
                ),
            )

            return {
                "run": run,
                "state": result,
            }

        except Exception as exc:
            workflow_error = self._record_failure(run, exc)
            raise workflow_error from exc

    def approve_action(
        self,
        action_id,
        approver_id: str,
        comments: str | None = None,
    ):

        approval = self.approval_service.decide(
            action_id=action_id,
            approver_id=approver_id,
            decision=ApprovalDecision.APPROVED,
            comments=comments,
        )

        return approval

    def reject_action(
        self,
        action_id,
        approver_id: str,
        comments: str | None = None,
    ):

        approval = self.approval_service.decide(
            action_id=action_id,
            approver_id=approver_id,
            decision=ApprovalDecision.REJECTED,
            comments=comments,
        )

        stored = self.action_repository.get_action(action_id)

        if stored:
            proposal, _ = stored
            run = self.run_repository.get(proposal.run_id)

            if run:
                self._save_lifecycle(
                    run,
                    ExecutionStatus.ESCALATED,
                    execution_finished=True,
                )

        return approval

    def execute_action(self, action_id):

        stored = self.action_repository.get_action(action_id)

        if stored is None:
            raise KeyError(f"Action not found: {action_id}")

        proposal, _ = stored
        run = self.run_repository.get(proposal.run_id)

        try:
            record = self.execution_service.execute_approved_action(
                action_id
            )

            if run:
                final_status = (
                    ExecutionStatus.COMPLETED
                    if record.status == ActionStatus.VERIFIED
                    else ExecutionStatus.FAILED
                )

                self._save_lifecycle(
                    run,
                    final_status,
                    execution_finished=True,
                )

            return record

        except Exception:
            if run:
                self._save_lifecycle(
                    run,
                    ExecutionStatus.FAILED,
                    error_message="Action execution failed.",
                    execution_finished=True,
                )
            raise

    def get_run(self, run_id):
        return self.run_repository.get(run_id)

    def resume(self, run_id):
        run = self.run_repository.get(run_id)

        if run is None:
            raise KeyError(f"Run not found: {run_id}")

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
            result = self.graph.invoke(
                None,
                config=self._graph_config(run),
            )

            final_status = self._execution_status(result)

            run = self._save_lifecycle(
                run,
                final_status,
                execution_finished=(
                    final_status
                    != ExecutionStatus.WAITING_FOR_APPROVAL
                ),
            )

            return {"run": run, "state": result}

        except Exception as exc:
            workflow_error = self._record_failure(run, exc)
            raise workflow_error from exc

    def close(self):
        if self._owns_checkpoint_store:
            self.checkpoint_store.close()