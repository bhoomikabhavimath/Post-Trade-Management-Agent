from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Request

from app.domain.models import ExceptionRecord
from app.schemas.actions import (
    ActionDecisionRequest,
    CreateExceptionRequest,
)


router = APIRouter()


def get_coordinator(request: Request):
    return request.app.state.coordinator


@router.post("/exceptions")
def create_exception(
    payload: CreateExceptionRequest,
    request: Request,
):
    coordinator = get_coordinator(request)

    exception = ExceptionRecord(
        trade_id=payload.trade_id,
        category=payload.category,
        priority=payload.priority,
        description=payload.description,
    )

    try:
        result = coordinator.execute(exception)
        return result

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc


@router.get("/actions/{action_id}")
def get_action(
    action_id: UUID,
    request: Request,
):
    coordinator = get_coordinator(request)

    stored = coordinator.action_repository.get_action(
        action_id
    )

    if stored is None:
        raise HTTPException(
            status_code=404,
            detail="Action not found.",
        )

    proposal, validation = stored

    approval = coordinator.action_repository.get_approval(
        action_id
    )

    return {
        "proposal": proposal,
        "policy_validation": validation,
        "approval": approval,
    }


@router.post("/actions/{action_id}/approve")
def approve_action(
    action_id: UUID,
    payload: ActionDecisionRequest,
    request: Request,
    x_approver_id: str = Header(),
):
    coordinator = get_coordinator(request)

    try:
        return coordinator.approve_action(
            action_id=action_id,
            approver_id=x_approver_id,
            comments=payload.comments,
        )

    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc

    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc

    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/actions/{action_id}/reject")
def reject_action(
    action_id: UUID,
    payload: ActionDecisionRequest,
    request: Request,
    x_approver_id: str = Header(),
):
    coordinator = get_coordinator(request)

    try:
        return coordinator.reject_action(
            action_id=action_id,
            approver_id=x_approver_id,
            comments=payload.comments,
        )

    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc

    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc

    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/actions/{action_id}/execute")
def execute_action(
    action_id: UUID,
    request: Request,
):
    coordinator = get_coordinator(request)

    try:
        return coordinator.execute_action(action_id)

    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc

    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc

    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc