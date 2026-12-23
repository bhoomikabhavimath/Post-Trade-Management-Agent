from pathlib import Path

from langchain_core.documents import Document
from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import get_settings
from app.rag.policy_catalog import POLICY_CATALOG


PROJECT_ROOT = Path(__file__).resolve().parents[2]

POLICY_DIRECTORY = (
    PROJECT_ROOT / "app" / "policies" / "documents"
)


def build_vector_store() -> Chroma:
    settings = get_settings()

    if not settings.openai_api_key:
        raise RuntimeError(
            "OPENAI_API_KEY is required for policy embeddings."
        )

    embeddings = OpenAIEmbeddings(
        model=settings.openai_embedding_model,
        api_key=settings.openai_api_key,
    )

    return Chroma(
        collection_name="ptm_business_policies",
        embedding_function=embeddings,
        persist_directory=settings.policy_vector_store_path,
    )


def load_policy_documents() -> list[Document]:
    documents = []

    for policy in POLICY_CATALOG:
        file_path = POLICY_DIRECTORY / policy["filename"]

        if not file_path.exists():
            raise FileNotFoundError(
                f"Policy document not found: {file_path}"
            )

        content = file_path.read_text(encoding="utf-8")

        documents.append(
            Document(
                page_content=content,
                metadata={
                    key: value
                    for key, value in policy.items()
                    if key != "filename"
                },
            )
        )

    return documents


def ingest_policies() -> int:
    vector_store = build_vector_store()

    documents = load_policy_documents()

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=800,
        chunk_overlap=120,
    )

    chunks = splitter.split_documents(documents)

    # Remove existing chunks for these policy IDs before
    # re-ingestion. This makes repeated ingestion idempotent
    # for the current catalog.
    for policy in POLICY_CATALOG:
        vector_store.delete(
            where={"policy_id": policy["policy_id"]}
        )

    ids = []

    for index, chunk in enumerate(chunks):
        policy_id = chunk.metadata["policy_id"]
        version = chunk.metadata["version"]

        ids.append(
            f"{policy_id}:{version}:{index}"
        )

    vector_store.add_documents(
        documents=chunks,
        ids=ids,
    )

    return len(chunks)


if __name__ == "__main__":
    count = ingest_policies()
    print(f"Successfully indexed {count} policy chunks.")