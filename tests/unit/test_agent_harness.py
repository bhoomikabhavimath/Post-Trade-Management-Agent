import time

import pytest

from uuid import uuid4

from app.core.execution_context import AgentInvocationContext

from app.domain.enums import AgentExecutionStatus

from app.harness.agent_registry import (
    AgentAlreadyRegisteredError,
    AgentNotRegisteredError,
    AgentRegistry,
)

from app.harness.execution_manager import (
    AgentExecutionManager,
    AgentExecutionTimeout,
)

from app.infrastructure.repositories.agent_execution_repository import (
    SQLiteAgentExecutionRepository,
)


class FakeAgent:
    def __init__(self):
        self.calls = 0

    def run(self):
        self.calls += 1
        return "completed"


def make_context():
    return AgentInvocationContext(
        run_id=uuid4(),
        correlation_id=uuid4(),
        exception_id=uuid4(),
        trade_id="TRD001",
        metadata={
            "exception_category": "settlement_failure",
        },
    )


def build_manager(tmp_path, agent, **kwargs):

    registry = AgentRegistry()

    registry.register(
        name="investigation",
        agent=agent,
        description="Test investigation agent",
        capabilities=("evidence_analysis",),
    )

    repository = SQLiteAgentExecutionRepository(
        str(tmp_path / "agent_runs.db")
    )

    manager = AgentExecutionManager(
        registry=registry,
        repository=repository,
        **kwargs,
    )

    return manager, repository


def test_registry_registers_and_retrieves_agent():

    registry = AgentRegistry()
    agent = FakeAgent()

    registry.register(
        name="investigation",
        agent=agent,
        description="Investigation agent",
    )

    definition = registry.get("investigation")

    assert definition.agent is agent
    assert definition.name == "investigation"
    assert registry.contains("investigation")


def test_registry_rejects_duplicate_agent():

    registry = AgentRegistry()
    agent = FakeAgent()

    registry.register(
        name="investigation",
        agent=agent,
        description="Investigation agent",
    )

    with pytest.raises(AgentAlreadyRegisteredError):
        registry.register(
            name="investigation",
            agent=FakeAgent(),
            description="Duplicate agent",
        )


def test_registry_rejects_unknown_agent():

    registry = AgentRegistry()

    with pytest.raises(AgentNotRegisteredError):
        registry.get("unknown")


def test_execution_manager_records_success(tmp_path):

    agent = FakeAgent()

    manager, repository = build_manager(
        tmp_path,
        agent,
    )

    context = make_context()

    result = manager.execute(
        agent_name="investigation",
        context=context,
        operation=lambda registered_agent, ctx: (
            registered_agent.run()
        ),
    )

    assert result == "completed"
    assert agent.calls == 1

    records = repository.get_by_run(context.run_id)

    assert len(records) == 1
    assert records[0].status == AgentExecutionStatus.SUCCEEDED
    assert records[0].attempt == 1
    assert records[0].duration_ms is not None


def test_execution_manager_retries_connection_failure(tmp_path):

    class FailOnceAgent:
        def __init__(self):
            self.calls = 0

        def run(self):
            self.calls += 1

            if self.calls == 1:
                raise ConnectionError(
                    "Temporary service failure"
                )

            return "completed"

    agent = FailOnceAgent()

    manager, repository = build_manager(
        tmp_path,
        agent,
        max_attempts=2,
        retry_backoff_seconds=0,
    )

    context = make_context()

    result = manager.execute(
        agent_name="investigation",
        context=context,
        operation=lambda registered_agent, ctx: (
            registered_agent.run()
        ),
    )

    records = repository.get_by_run(context.run_id)

    assert result == "completed"
    assert agent.calls == 2
    assert len(records) == 2

    assert records[0].status == AgentExecutionStatus.FAILED
    assert records[1].status == AgentExecutionStatus.SUCCEEDED


def test_execution_manager_does_not_retry_value_error(tmp_path):

    agent = FakeAgent()

    manager, repository = build_manager(
        tmp_path,
        agent,
        max_attempts=3,
        retry_backoff_seconds=0,
    )

    context = make_context()

    def fail(agent, context):
        raise ValueError("Invalid investigation input")

    with pytest.raises(ValueError):
        manager.execute(
            agent_name="investigation",
            context=context,
            operation=fail,
        )

    records = repository.get_by_run(context.run_id)

    assert len(records) == 1
    assert records[0].status == AgentExecutionStatus.FAILED
    assert records[0].error_type == "ValueError"


def test_execution_manager_records_timeout(tmp_path):

    agent = FakeAgent()

    manager, repository = build_manager(
        tmp_path,
        agent,
        max_attempts=1,
        timeout_seconds=0.01,
    )

    context = make_context()

    def slow_operation(agent, context):
        time.sleep(0.03)
        return "completed"

    with pytest.raises(AgentExecutionTimeout):
        manager.execute(
            agent_name="investigation",
            context=context,
            operation=slow_operation,
        )

    records = repository.get_by_run(context.run_id)

    assert len(records) == 1
    assert records[0].status == AgentExecutionStatus.TIMED_OUT