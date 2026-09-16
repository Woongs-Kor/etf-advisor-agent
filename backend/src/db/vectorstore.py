"""PostgreSQL(pgvector) 벡터스토어 연결 및 임베딩 적재"""

import re
from pathlib import Path

from langchain_core.documents import Document
from langchain_postgres import PGVector
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src.agent.llm import get_embeddings
from src.config import PRODUCTS_MD_DIR, load_settings

COLLECTION_NAME = "gwangju_etf_products"

FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n\n(.*)$", re.DOTALL)

# 실측(experiments/run.py 청크 크기 스윕) 결과, 상품 문서를 통째로(2000자) 쓰는
# 것보다 훨씬 잘게(100자) 쪼갤 때 테마 검색 정확도가 크게 올라감(Precision@10
# 0.639→0.872, Hit Rate 0.889→1.000) — "테마: 반도체"처럼 핵심 필드 한 줄이
# 거의 독립된 청크가 되면서 매칭이 훨씬 날카로워짐. 대신 검색 결과로 잘게 쪼개진
# 조각 하나만 보여주면 보수·수익률 같은 다른 정보가 함께 안 딸려오므로, 실제
# LLM에게 보여줄 때는 read_full_content()로 원본 상품 문서 전체를 다시 불러옴
# (검색은 잘게, 표시는 통째로 — parent document retrieval 패턴. tools.py 참고).
CHUNK_SIZE = 100
CHUNK_OVERLAP = 10

_splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)


def get_vectorstore() -> PGVector:
    """PGVector 벡터스토어 인스턴스를 반환함 (테이블이 없으면 자동 생성)."""
    settings = load_settings()
    return PGVector(
        embeddings=get_embeddings(),
        collection_name=COLLECTION_NAME,
        connection=settings.database_url,
        use_jsonb=True,
    )


def _parse_markdown_file(path: Path) -> Document:
    """프론트매터가 포함된 Markdown 파일을 LangChain Document로 변환함."""
    text = path.read_text(encoding="utf-8")
    match = FRONTMATTER_RE.match(text)

    metadata: dict[str, str] = {"source_path": str(path)}
    content = text

    if match:
        frontmatter_raw, content = match.groups()
        for line in frontmatter_raw.splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                metadata[key.strip()] = value.strip()

    return Document(page_content=content, metadata=metadata)


def load_markdown_documents(data_dir: Path = PRODUCTS_MD_DIR) -> list[Document]:
    """data/products/*.md 전체를 Document 리스트로 로드함."""
    paths = sorted(data_dir.glob("**/*.md"))
    return [_parse_markdown_file(p) for p in paths]


def read_full_content(source_path: str) -> str:
    """청크(조각)의 source_path로 원본 상품 문서 전체(프론트매터 제외 본문)를
    다시 읽어옴 — 검색은 잘게 쪼갠 청크로 하되, LLM에게 보여줄 땐 그 청크가
    속한 상품의 전체 내용(보수·수익률 등 포함)을 보여주기 위함."""
    return _parse_markdown_file(Path(source_path)).page_content


def chunk_documents(documents: list[Document]) -> list[Document]:
    """긴 문서를 임베딩 가능한 크기로 분할함.

    청크가 1개뿐인 문서는 원본 id를 그대로 쓰고, 여러 개로 나뉘면
    `{원본id}::chunk{n}`로 구분함.
    """
    chunked: list[Document] = []
    for doc in documents:
        base_id = doc.metadata.get("id", doc.metadata["source_path"])
        pieces = _splitter.split_text(doc.page_content)

        if len(pieces) == 1:
            chunked.append(doc)
            continue

        for i, piece in enumerate(pieces):
            metadata = {**doc.metadata, "id": f"{base_id}::chunk{i}", "parent_id": base_id}
            chunked.append(Document(page_content=piece, metadata=metadata))

    return chunked


def embed_and_store(documents: list[Document]) -> None:
    """Document를 청크로 나눈 뒤 배치로 임베딩하여 pgvector에 적재함.

    이미 적재된 id는 건너뛰어, 재실행해도 처음부터 다시 임베딩하지 않음.
    """
    if not documents:
        print("적재할 문서가 없습니다. 먼저 scripts/convert_xlsx.py를 실행하세요.")
        return

    chunks = chunk_documents(documents)
    if len(chunks) != len(documents):
        print(f"{len(documents)}개 문서를 {len(chunks)}개 청크로 분할했습니다.")

    vectorstore = get_vectorstore()

    all_ids = [doc.metadata.get("id", doc.metadata["source_path"]) for doc in chunks]
    existing_ids = {d.id for d in vectorstore.get_by_ids(all_ids)}
    pending = [(doc, doc_id) for doc, doc_id in zip(chunks, all_ids) if doc_id not in existing_ids]

    if existing_ids:
        print(f"이미 적재된 {len(existing_ids)}개 청크는 건너뜁니다.")
    if not pending:
        print("모든 청크가 이미 적재되어 있습니다.")
        return

    batch_size = 16
    for i in range(0, len(pending), batch_size):
        batch = pending[i : i + batch_size]
        docs = [doc for doc, _ in batch]
        ids = [doc_id for _, doc_id in batch]
        vectorstore.add_documents(docs, ids=ids)
        print(f"  적재 {len(existing_ids) + i + len(batch)}/{len(chunks)}")

    print(f"{len(chunks)}개 청크를 '{COLLECTION_NAME}' 컬렉션에 적재했습니다.")
