
# import logging

# from fastapi import FastAPI

# from app.core.config import get_settings
# from app.core.logging import setup_logging

# setup_logging()

# settings = get_settings()
# logger = logging.getLogger(__name__)

# app = FastAPI(
#     title=settings.app_name,
#     version=settings.app_version,
#     description="Agentic investigation and resolution of post-trade exceptions",
# )


# @app.get("/health")
# async def health_check():
#     logger.info("Health check requested")

#     return {
#         "status": "healthy",
#         "application": settings.app_name,
#         "environment": settings.environment,
#     }

from uuid import uuid4

from app.agent.graph import build_investigation_graph
from app.domain.enums import ExceptionType

def main():

    graph = build_investigation_graph()

    initial_state = {
        "run_id": str(uuid4()),
        "correlation_id": str(uuid4()),

        "exception_id": "EXC001",
        "exception_type": ExceptionType.SETTLEMENT_INSTRUCTION_MISMATCH,
        "trade_id": "TRD001",

        "source_system": "SETTLEMENT_SYSTEM",
        "description": "Settlement date mismatch detected",

        "errors": [],
    }

    result = graph.invoke(initial_state)

    print("\n========== INVESTIGATION RESULT ==========")

    print("Run ID:", result.get("run_id"))
    print("Exception ID:", result.get("exception_id"))
    print("Trade ID:", result.get("trade_id"))
    print("Status:", result.get("status"))

    print("\nDiscrepancies:")

    for discrepancy in result.get("discrepancies", []):
        print(
            discrepancy.field_name,
            discrepancy.internal_value,
            discrepancy.external_value,
        )

    print("\nMessage:", result.get("investigation_message"))

    if result.get("errors"):
        print("\nErrors:", result["errors"])

if __name__ == "__main__":
    main()