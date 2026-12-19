
import json
from typing import Protocol

from app.agent.prompts.investigation import (
    INVESTIGATION_SYSTEM_PROMPT,
    INVESTIGATION_USER_PROMPT,
)
from app.domain.schemas import InvestigationAnalysis


class StructuredChatModel(Protocol):
    """
    Minimal interface required from a structured chat model.

    This abstraction allows us to inject a fake model in unit tests
    instead of making real OpenAI API calls.
    """

    def invoke(
        self,
        messages: list[tuple[str, str]],
    ) -> InvestigationAnalysis:
        ...


class InvestigationAgent:
    """
    Performs evidence-grounded reasoning for one post-trade exception.

    The agent has no tools and cannot execute corrective actions.
    """

    def __init__(
        self,
        model: StructuredChatModel,
    ) -> None:
        self._model = model

    def analyze(
        self,
        state: dict,
    ) -> InvestigationAnalysis:

        # Step 1: Prepare the evidence available to the LLM.
        evidence = self._build_evidence(state)

        # Step 2: Prepare the exception context.
        exception_context = {
            "exception_id": state.get("exception_id"),
            "exception_type": getattr(
                state.get("exception_type"),
                "value",
                state.get("exception_type"),
            ),
            "trade_id": state.get("trade_id"),
            "source_system": state.get("source_system"),
            "description": state.get("description"),
        }

        # Step 3: Construct the user prompt.
        user_prompt = INVESTIGATION_USER_PROMPT.format(
            exception_context=json.dumps(
                exception_context,
                default=str,
            ),
            evidence=json.dumps(
                evidence,
                default=str,
            ),
        )

        # Step 4: Invoke the structured chat model.
        result = self._model.invoke(
            [
                ("system", INVESTIGATION_SYSTEM_PROMPT),
                ("human", user_prompt),
            ]
        )

        # Step 5: Validate evidence provenance.
        # The LLM must not refer to records it never received.
        allowed_evidence_ids = set(evidence.keys())

        unsupported_ids = (
            set(result.evidence_used) - allowed_evidence_ids
        )

        if unsupported_ids:
            raise ValueError(
                "Model referenced evidence identifiers that were not "
                "supplied: "
                + ", ".join(sorted(unsupported_ids))
            )

        # Step 6: Human review is mandatory in Phase 4A.
        if not result.requires_human_review:
            result = result.model_copy(
                update={
                    "requires_human_review": True
                }
            )

        return result

    @staticmethod
    def _build_evidence(
        state: dict,
    ) -> dict:

        evidence = {}

        trade = state.get("trade_record")
        confirmation = state.get("confirmation_record")
        instruction = state.get("settlement_instruction")

        if trade is not None:
            evidence["trade_record"] = trade.model_dump(
                mode="json"
            )

        if confirmation is not None:
            evidence["confirmation_record"] = (
                confirmation.model_dump(mode="json")
            )

        if instruction is not None:
            evidence["settlement_instruction"] = (
                instruction.model_dump(mode="json")
            )

        for index, discrepancy in enumerate(
            state.get("discrepancies", [])
        ):
            evidence[f"discrepancy_{index}"] = (
                discrepancy.model_dump()
            )

        return evidence


def build_openai_investigation_agent(
    *,
    api_key: str,
    model_name: str,
    temperature: float = 0.0,
    timeout_seconds: float = 30.0,
) -> InvestigationAgent:
    """
    Construct the OpenAI-backed investigation agent.

    ChatOpenAI is imported inside this factory so that:
    - Unit tests can use a fake model.
    - An API key is not required at module-import time.
    - The domain agent remains independent of OpenAI-specific code.
    """

    from langchain_openai import ChatOpenAI

    chat_model = ChatOpenAI(
        api_key=api_key,
        model=model_name,
        temperature=temperature,
        timeout=timeout_seconds,
        max_retries=2,
    )

    structured_model = chat_model.with_structured_output(
        InvestigationAnalysis
    )

    return InvestigationAgent(structured_model)
