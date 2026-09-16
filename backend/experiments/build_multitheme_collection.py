"""단일 테마 텍스트로 이미 운영 중인 컬렉션(gwangju_etf_products)과 별도로,
다중 테마 텍스트를 반영한 두 번째 컬렉션을 영구적으로 만듦.

운영 컬렉션·마크다운 원본(data/products/*.md)은 전혀 안 건드림 — 문서 본문의
"테마: {theme}" 한 줄만 메모리 상에서 다중 테마로 바꾼 뒤, 별도 컬렉션 이름으로
새로 임베딩함. 두 컬렉션은 compare_collections.py로 비교함.

사용법:
    python -m experiments.build_multitheme_collection
"""

import re

from langchain_core.documents import Document
from langchain_postgres import PGVector

from experiments.multi_theme import classify_themes_multi
from src.agent.llm import get_embeddings
from src.config import load_settings
from src.db.vectorstore import chunk_documents, load_markdown_documents

MULTI_THEME_COLLECTION = "gwangju_etf_products_multitheme"

_THEME_LINE_RE = re.compile(r"^테마: .+$", re.MULTILINE)


def _rewrite_with_multi_theme(doc: Document) -> tuple[Document, list[str]]:
    themes = classify_themes_multi(doc.metadata.get("product_name", ""), doc.metadata.get("product_type", ""))
    new_content = _THEME_LINE_RE.sub(f"테마: {', '.join(themes)}", doc.page_content, count=1)
    new_metadata = {**doc.metadata, "themes_multi": themes}
    return Document(page_content=new_content, metadata=new_metadata), themes


def build() -> None:
    documents = load_markdown_documents()

    rewritten = []
    growth = 0
    for doc in documents:
        new_doc, themes = _rewrite_with_multi_theme(doc)
        if len(themes) > 1:
            growth += 1
        rewritten.append(new_doc)

    print(f"{len(documents)}개 상품 중 {growth}개가 테마 2개 이상으로 늘어남")

    chunks = chunk_documents(rewritten)  # 운영과 동일한 청킹 조건으로 비교가 공정하게 함

    settings = load_settings()

    def _new_store() -> PGVector:
        return PGVector(
            embeddings=get_embeddings(),
            collection_name=MULTI_THEME_COLLECTION,
            connection=settings.database_url,
            use_jsonb=True,
        )

    _new_store().delete_collection()
    store = _new_store()

    # langchain_pg_embedding의 id는 컬렉션 범위가 아니라 테이블 전체에서 유일해야
    # 해서(PRIMARY KEY가 id 단독), 원본 상품 id를 그대로 쓰면 운영 컬렉션의
    # "ETF-0001"과 충돌해 조용히 저장이 안 됨(experiments/run.py에서 실측한 문제와
    # 동일). 저장용 id만 컬렉션명으로 네임스페이싱하고, metadata["id"]는 원본
    # 그대로 둬서 채점 시 원래 상품 id로 조회 가능하게 함.
    ids = [f"{MULTI_THEME_COLLECTION}::{doc.metadata.get('id', doc.metadata['source_path'])}" for doc in chunks]

    batch_size = 16
    for i in range(0, len(chunks), batch_size):
        store.add_documents(chunks[i : i + batch_size], ids=ids[i : i + batch_size])
        print(f"  적재 {min(i + batch_size, len(chunks))}/{len(chunks)}")

    print(f"'{MULTI_THEME_COLLECTION}' 컬렉션에 {len(chunks)}개 청크 적재 완료 (운영 컬렉션은 그대로 유지됨)")


if __name__ == "__main__":
    build()
