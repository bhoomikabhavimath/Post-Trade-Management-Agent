from app.agent.state import InvestigationState


def build_policy_retrieval_node(retriever):
    def retrieve_policies_node(
        state: InvestigationState,
    ) -> dict:

        exception_type = state["exception_type"]

        exception_type_value = getattr(
            exception_type,
            "value",
            exception_type,
        )

        query_parts = [
            str(exception_type_value),
            str(state.get("root_cause") or ""),
            str(state.get("recommended_action") or ""),
        ]

        query_parts.extend(
            discrepancy.description
            for discrepancy in state.get("discrepancies", [])
        )

        policies = retriever.retrieve(
            exception_type=exception_type_value,
            query=" ".join(query_parts),
        )

        return {
            "retrieved_policies": policies,
            "current_step": "policy_retrieval",
        }

    return retrieve_policies_node