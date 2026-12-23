from datetime import date

import pytest

from app.decision.action_planner import ActionPlanner
from app.decision.policy_engine import PolicyEngine
from app.domain.action_schemas import ActionProposal
from app.domain.enums import (
    ActionStatus,
    ApprovalDecision,
    ExceptionType,
    PolicyDecision,
)
from app.infrastructure.repositories.action_repository import (
    SQLiteActionRepository,
)
from app.infrastructure.repositories.trade_repository import (
    InMemoryTradeRepository,
)
from app.infrastructure.simulated_settlement_api import (
    SimulatedSettlementAPI,
)
from app.services.approval_service import ApprovalService
from app.services.execution_service import ExecutionService


def make_action_context(repository):

    policies = [
        {
            "policy_id": "POL-SET-001",
            "document_name": "Settlement Instruction Policy",
            "section": "Rules",
            "version": "1.0",
        }
    ]

    return {
        "run_id": "RUN001",
        "exception_id": "EXC001",
        "trade_id": "TRD001",
        "exception_type": (
            ExceptionType.SETTLEMENT_INSTRUCTION_MISMATCH
        ),
        "trade_record": repository.get_trade("TRD001"),
        "confirmation_record": repository.get_confirmation("TRD001"),
        "settlement_instruction": (
            repository.get_settlement_instruction("TRD001")
        ),
        "retrieved_policies": policies,
        "evidence_used": [
            "trade_record",
            "confirmation_record",
            "settlement_instruction",
        ],
        "discrepancies": [],
    }


def prepare_action(tmp_path):

    trade_repository = InMemoryTradeRepository()

    state = make_action_context(trade_repository)

    proposal = ActionPlanner().create_proposal(state)

    validation = PolicyEngine().validate(
        proposal=proposal,
        state=state,
    )

    assert validation.decision == PolicyDecision.ALLOWED

    proposal = proposal.model_copy(
        update={"status": ActionStatus.PENDING_APPROVAL}
    )

    action_repository = SQLiteActionRepository(
        str(tmp_path / "actions.db")
    )

    action_repository.save_action(
        proposal,
        validation,
    )

    return trade_repository, action_repository, proposal


def test_authorised_human_can_approve_action(tmp_path):

    _, repository, proposal = prepare_action(tmp_path)

    service = ApprovalService(
        repository,
        {"operations_user_1"},
    )

    approval = service.decide(
        action_id=proposal.action_id,
        approver_id="operations_user_1",
        decision=ApprovalDecision.APPROVED,
        comments="Evidence verified.",
    )

    assert approval.decision == ApprovalDecision.APPROVED

    stored, _ = repository.get_action(proposal.action_id)

    assert stored.status == ActionStatus.APPROVED


def test_unauthorised_user_cannot_approve(tmp_path):

    _, repository, proposal = prepare_action(tmp_path)

    service = ApprovalService(
        repository,
        {"operations_user_1"},
    )

    with pytest.raises(PermissionError):
        service.decide(
            action_id=proposal.action_id,
            approver_id="unknown_user",
            decision=ApprovalDecision.APPROVED,
        )


def test_rejected_action_cannot_execute(tmp_path):

    trade_repository, repository, proposal = prepare_action(
        tmp_path
    )

    approval_service = ApprovalService(
        repository,
        {"operations_user_1"},
    )

    approval_service.decide(
        action_id=proposal.action_id,
        approver_id="operations_user_1",
        decision=ApprovalDecision.REJECTED,
    )

    execution_service = ExecutionService(
        repository,
        SimulatedSettlementAPI(trade_repository),
    )

    with pytest.raises(PermissionError):
        execution_service.execute_approved_action(
            proposal.action_id
        )


def test_approved_action_executes_and_is_verified(tmp_path):

    trade_repository, repository, proposal = prepare_action(
        tmp_path
    )

    approval_service = ApprovalService(
        repository,
        {"operations_user_1"},
    )

    approval_service.decide(
        action_id=proposal.action_id,
        approver_id="operations_user_1",
        decision=ApprovalDecision.APPROVED,
    )

    execution_service = ExecutionService(
        repository,
        SimulatedSettlementAPI(trade_repository),
    )

    result = execution_service.execute_approved_action(
        proposal.action_id
    )

    assert result.status == ActionStatus.VERIFIED
    assert result.verified is True

    updated_instruction = (
        trade_repository.get_settlement_instruction("TRD001")
    )

    assert updated_instruction.settlement_date == date(2026, 12, 11)

    # Repeating the request must return the existing execution.
    repeated = execution_service.execute_approved_action(
        proposal.action_id
    )

    assert repeated.execution_id == result.execution_id


def test_duplicate_approval_is_rejected(tmp_path):

    _, repository, proposal = prepare_action(tmp_path)

    service = ApprovalService(
        repository,
        {"operations_user_1"},
    )

    service.decide(
        action_id=proposal.action_id,
        approver_id="operations_user_1",
        decision=ApprovalDecision.APPROVED,
    )

    with pytest.raises(ValueError):
        service.decide(
            action_id=proposal.action_id,
            approver_id="operations_user_1",
            decision=ApprovalDecision.APPROVED,
        )