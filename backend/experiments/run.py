"""검색 설정(청킹/질의 템플릿/top_k)별 성능을 빠르게 비교하는 실험 스크립트.

eval/과의 차이가 핵심임:
- eval/candidates_to_label.csv 는 사람이 직접 관련 여부를 채점한 "공식 성적표"임.
  설정을 하나 바꿀 때마다 사람이 다시 라벨링해야 해서 반복 실험에는 너무 느림.
- 여기(experiments/)는 사람 라벨 대신 "검색된 상품의 카탈로그 테마가 질의가
  요청한 테마와 같은가"를 자동 정답(proxy label)으로 써서 채점함. 사람 없이
  설정을 수십 개씩 즉시 돌려볼 수 있지만, 정확도는 gold label보다 거칠음
  (예: 실제로는 관련 있어도 카탈로그 상 다른 테마로 분류된 상품은 오답 처리됨).

그래서 이 스크립트는 "1차 스크리닝" 용도로만 쓰고, 여기서 좋아 보인 설정은
반드시 eval/compute_metrics.py 기반 정식 평가(사람 라벨)로 다시 확인할 것.

기존에 서비스가 쓰는 pgvector 컬렉션(gwangju_etf_products)과 data/products/*.md
원본은 전혀 건드리지 않음 — 설정마다 별도의 임시 컬렉션(exp_chunk*)에 새로
임베딩하고, 끝나면(에러가 나도) 전부 지움.

사용법:
    python -m experiments.run              # 전체 설정(experiments/configs.py) 실행
    python -m experiments.run --limit 30   # 상품 30개만 써서 빠르게 동작 확인(스모크 테스트)
"""

import argparse
import csv
import math
import time
from pathlib import Path

from langchain_core.documents import Document
from langchain_postgres import PGVector
from langchain_text_splitters import RecursiveCharacterTextSplitter

from experiments.configs import CONFIGS, RetrievalConfig
from src.agent.llm import get_embeddings
from src.catalog.data import get_by_id, load_products
from src.config import load_settings
from src.db.vectorstore import load_markdown_documents

EXPERIMENTS_DIR = Path(__file__).resolve().parent
RESULTS_CSV = EXPERIMENTS_DIR / "results.csv"

# eval/build_labeling_csv.py와 동일한 고정값 — 같은 질의 세트여야 두 결과가 비교 의미가 있음.
FIXED_RISK_PROFILE = "적극투자형"


def _themes() -> list[str]:
    return sorted({p["theme"] for p in load_products()})


def _chunk(documents: list[Document], chunk_size: int, chunk_overlap: int) -> list[Document]:
    """src.db.vectorstore.chunk_documents()와 같은 규칙(청크 1개면 원본 id 유지,
    여러 개면 {id}::chunk{n})을 쓰되, 크기를 실험별로 바꿀 수 있게 분리한 버전."""
    splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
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
    return chunked


def _build_experiment_store(collection_name: str, documents: list[Document]) -> PGVector:
    """collection_name 전용 임시 컬렉션에 documents를 임베딩해 적재함.

    이전에 중단된 실험이 같은 이름의 컬렉션을 남겨뒀을 수 있어, 적재 전에 먼저
    지우고 시작함(운영 컬렉션과 이름이 겹칠 일은 없으니 안전함).
    """
    settings = load_settings()

    def _new_store() -> PGVector:
        return PGVector(
            embeddings=get_embeddings(),
            collection_name=collection_name,
            connection=settings.database_url,
            use_jsonb=True,
        )

    _new_store().delete_collection()
    # delete_collection()은 컬렉션 행 자체를 지워버려서, 이어서 바로 add_documents를
    # 부르면 "Collection not found"가 남 — PGVector를 새로 만들어 컬렉션을 다시 생성함.
    store = _new_store()

    # langchain_pg_embedding의 id는 컬렉션 범위가 아니라 테이블 전체에서 유일해야
    # 함(PRIMARY KEY가 collection_id 없이 id 단독임) — 그래서 원본 상품 id를 그대로
    # 쓰면 이미 운영 컬렉션에 있는 "ETF-0001" 같은 id와 충돌해 조용히 저장이 안 됨
    # (에러 없이 무시됨, 운영 데이터는 안 건드림). 저장용 id만 컬렉션명으로 네임스페이싱
    # 하고, doc.metadata["id"]는 그대로 둬서 채점 시 원래 상품 id로 조회 가능하게 함.
    ids = [f"{collection_name}::{doc.metadata.get('id', doc.metadata['source_path'])}" for doc in documents]
    batch_size = 16
    for i in range(0, len(documents), batch_size):
        store.add_documents(documents[i : i + batch_size], ids=ids[i : i + batch_size])
    return store


def wilson_ci(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """이항 비율의 Wilson score 신뢰구간(eval/compute_metrics.py와 동일한 계산)."""
    if n == 0:
        return (0.0, 0.0)
    phat = successes / n
    denom = 1 + z**2 / n
    center = phat + z**2 / (2 * n)
    margin = z * math.sqrt(phat * (1 - phat) / n + z**2 / (4 * n**2))
    return ((center - margin) / denom, (center + margin) / denom)


def _score_config(store: PGVector, config: RetrievalConfig, themes: list[str]) -> dict:
    """카탈로그 테마 일치를 proxy 정답으로 Precision@k / Hit Rate@k / MRR을 계산함."""
    per_query = []
    for theme in themes:
        query_text = config.query_template.format(risk_profile=FIXED_RISK_PROFILE, theme=theme)
        hits = store.similarity_search(query_text, k=config.top_k)

        flags = []
        for doc in hits:
            product_id = doc.metadata.get("parent_id") or doc.metadata.get("id", "")
            product = get_by_id(product_id)
            flags.append(bool(product and product["theme"] == theme))

        k = len(flags)
        num_relevant = sum(flags)
        reciprocal_rank = 0.0
        for rank, is_relevant in enumerate(flags, start=1):
            if is_relevant:
                reciprocal_rank = 1 / rank
                break

        per_query.append(
            {
                "precision_at_k": num_relevant / k if k else 0.0,
                "hit": num_relevant > 0,
                "reciprocal_rank": reciprocal_rank,
            }
        )

    n = len(per_query)
    hits_count = sum(1 for q in per_query if q["hit"])
    hit_lo, hit_hi = wilson_ci(hits_count, n)
    return {
        "config": config.name,
        "chunk_size": config.chunk_size,
        "chunk_overlap": config.chunk_overlap,
        "query_template": config.query_template,
        "top_k": config.top_k,
        "n_queries": n,
        "mean_precision_at_k": round(sum(q["precision_at_k"] for q in per_query) / n, 4),
        "hit_rate": round(hits_count / n, 4),
        "hit_rate_ci_lo": round(hit_lo, 4),
        "hit_rate_ci_hi": round(hit_hi, 4),
        "mrr": round(sum(q["reciprocal_rank"] for q in per_query) / n, 4),
    }


def run(limit: int | None = None) -> None:
    documents = load_markdown_documents()
    if limit is not None:
        documents = documents[:limit]
        print(f"--limit {limit}: 상품 {len(documents)}개로 축소해서 실행합니다(스모크 테스트용).\n")

    themes = sorted({doc.metadata.get("theme") for doc in documents if doc.metadata.get("theme")})

    # 문서 쪽 설정(chunk_size/overlap)이 같으면 임베딩을 재사용함 — 재임베딩은
    # 오래 걸리니, 질의 템플릿/top_k만 다른 설정끼리는 컬렉션을 공유함.
    stores: dict[tuple[int, int], PGVector] = {}
    results = []

    try:
        for config in CONFIGS:
            doc_key = (config.chunk_size, config.chunk_overlap)
            if doc_key not in stores:
                collection_name = f"exp_chunk{config.chunk_size}_{config.chunk_overlap}"
                print(f"[{config.name}] chunk_size={config.chunk_size}, overlap={config.chunk_overlap} 임베딩 중...")
                chunked = _chunk(documents, config.chunk_size, config.chunk_overlap)
                t0 = time.time()
                stores[doc_key] = _build_experiment_store(collection_name, chunked)
                print(f"  {len(chunked)}개 청크 임베딩 완료 ({time.time() - t0:.1f}초)")

            result = _score_config(stores[doc_key], config, themes)
            results.append(result)
            print(
                f"[{config.name}] precision@{config.top_k}={result['mean_precision_at_k']:.3f}  "
                f"hit_rate={result['hit_rate']:.3f} "
                f"(95% CI [{result['hit_rate_ci_lo']:.3f}, {result['hit_rate_ci_hi']:.3f}])  "
                f"mrr={result['mrr']:.3f}"
            )
    finally:
        print("\n임시 컬렉션 정리 중...")
        for store in stores.values():
            store.delete_collection()

    if not results:
        return

    with RESULTS_CSV.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)

    print(f"\n비교 결과 저장: {RESULTS_CSV}")
    print(
        "\n주의: 위 지표는 사람이 라벨링한 정답이 아니라 '카탈로그 테마 일치'를 자동 정답으로 "
        "쓴 근사치입니다. 여기서 유망해 보인 설정은 eval/candidates_to_label.csv 기반 "
        "정식 평가(eval/compute_metrics.py)로 다시 확인하세요."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=None, help="상품 수를 제한해서 빠르게 동작만 확인")
    args = parser.parse_args()
    run(limit=args.limit)
