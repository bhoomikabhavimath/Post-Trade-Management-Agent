from fastapi import APIRouter, HTTPException, Request

from app.schemas.trades import TradeIntakeRequest

router = APIRouter(
    prefix="/trades",
    tags=["Trades"],
)

@router.post("/intake")
def intake_trade(
    payload: TradeIntakeRequest,
    request: Request,
):

    coordinator = request.app.state.coordinator

    try:
        result = coordinator.intake_trade(payload)

        return result

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc