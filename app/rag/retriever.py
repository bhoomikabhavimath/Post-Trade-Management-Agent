from datetime import date

from app.rag.ingestion import build_vector_store


class PolicyRetriever:
    def __init__(self):
        self.vector_store = build_vector_store()

    def retrieve(
        self,
        *,
        exception_type: str,
        query: str,
        limit: int = 5,
    ) -> list[dict]:

        today = date.today()

        documents = self.vector_store.similarity_search(
            query=query,
            k=limit,
            filter={
                "$and": [
                    {
                        "exception_type": exception_type
                    },
                    {
                        "status": "active"
                    },
                ]
            },
        )

        results = []

        for document in documents:
            metadata = document.metadata

            effective_from = date.fromisoformat(
                metadata["effective_from"]
            )

            effective_to = (
                date.fromisoformat(metadata["effective_to"])
                if metadata.get("effective_to")
                else None
            )

            if effective_from > today:
                continue

            if effective_to and effective_to < today:
                continue

            results.append(
                {
                    "content": document.page_content,
                    "policy_id": metadata["policy_id"],
                    "document_name": metadata["document_name"],
                    "section": "Retrieved policy content",
                    "version": metadata["version"],
                    "exception_type": metadata["exception_type"],
                    "effective_from": metadata["effective_from"],
                    "effective_to": metadata.get("effective_to"),
                }
            )

        return results