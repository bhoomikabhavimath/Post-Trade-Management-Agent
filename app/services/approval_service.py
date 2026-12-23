from app.domain.action_schemas import ApprovalRecord
from app.domain.enums import (
    ApprovalDecision,
    PolicyDecision,
)


class ApprovalService:
    """
    Handles human approval decisions.

    An approval is accepted only for an action that passed
    deterministic policy validation and is pending approval.
    """

    def __init__(
        self,
        repository,
        authorised_approvers: set[str],
    ):
        self.repository = repository
        self.authorised_approvers = authorised_approvers

    def decide(
        self,
        *,
        action_id,
        approver_id: str,
        decision: ApprovalDecision,
        comments: str | None = None,
    ) -> ApprovalRecord:

        if approver_id not in self.authorised_approvers:
            raise PermissionError(
                "Approver is not authorised."
            )

        stored = self.repository.get_action(action_id)

        if stored is None:
            raise KeyError(
                f"Action not found: {action_id}"
            )

        proposal, validation = stored

        if validation.decision != PolicyDecision.ALLOWED:
            raise ValueError(
                "A policy-blocked action cannot be approved."
            )

        approval = ApprovalRecord(
            action_id=proposal.action_id,
            decision=decision,
            approver_id=approver_id,
            comments=comments,
        )

        self.repository.record_approval(approval)

        return approval