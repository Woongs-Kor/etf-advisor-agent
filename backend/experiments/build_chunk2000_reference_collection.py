"""운영 컬렉션(gwangju_etf_products)은 실측 결과에 따라 100자 청킹으로 전환했음
(src/db/vectorstore.py). 예전 방식(2000자, 상품당 거의 1청크)을 비교·백업용으로
별도 컬렉션에 남겨둠 — 에이전트는 이 컬렉션을 쓰지 않음, 순수 참고/롤백용.

사용법:
    python -m experiments.build_chunk2000_reference_collection
"""

from langchain_postgres import PGVector
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src.agent.llm import get_embeddings
from src.config import load_settings
from src.db.vectorstore import load_markdown_documents

REFERENCE_COLLECTION = "gwangju_etf_products_chunk2000"
CHUNK_SIZE = 2000
CHUNK_OVERLAP = 200


def build() -> None:
    from langchain_core.documents import Document

    documents = load_markdown_documents()
    splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)

    chunked: list[Document] = []
    for doc in documents:
        base_id = doc.metadata.get("id", doc.metadata["source_path"])
        pieces = splitter.split_text(doc.page_content)
        if len(pieces) == 1:
            chunked.append(doc)
            continue
        for i, piece in enumerate(pieces):
            metadata = {**doc.metadata, "id": f"{base_id}::chunk{i}", "parent_id": base_id}
            chunked.append(Document(page_content=piece, metadata=metadata))

    settings = load_settings()

    def _new_store() -> PGVector:
        return PGVector(
            embeddings=get_embeddings(),
            collection_name=REFERENCE_COLLECTION,
            connection=settings.database_url,
            use_jsonb=True,
        )

    _new_store().delete_collection()
    store = _new_store()

    ids = [doc.metadata.get("id", doc.metadata["source_path"]) for doc in chunked]
    batch_size = 16
    for i in range(0, len(chunked), batch_size):
        store.add_documents(chunked[i : i + batch_size], ids=ids[i : i + batch_size])
        print(f"  적재 {min(i + batch_size, len(chunked))}/{len(chunked)}")

    print(f"'{REFERENCE_COLLECTION}' 컬렉션에 {len(chunked)}개 청크 적재 완료 (운영 컬렉션은 100자 그대로 유지됨)")


if __name__ == "__main__":
    build()
