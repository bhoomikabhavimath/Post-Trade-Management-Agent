from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import get_settings
from app.core.logging import setup_logging
from app.harness.coordinator import InvestigationCoordinator
from app.api.routes.actions import router as actions_router
from app.api.routes.trades import router as trades_router


settings = get_settings()

setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    coordinator = InvestigationCoordinator()

    app.state.coordinator = coordinator

    yield

    coordinator.close()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "AI-assisted post-trade exception investigation "
        "and controlled resolution."
    ),
    lifespan=lifespan,
)


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": settings.app_name,
        "environment": settings.environment,
    }


app.include_router(actions_router)
app.include_router(trades_router)