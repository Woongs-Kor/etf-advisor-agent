"""사람이 직접 라벨링할 검색 품질 평가용 후보 CSV를 만듦.

기존 추천 파이프라인(src/agent, src/catalog 등)에는 손대지 않고 완전히 독립적으로
동작함 — 벡터DB에서 직접 유사도 검색만 해서 순수하게 "검색 단계"만 떼어내 평가함
(에이전트가 질의를 어떻게 재구성하는지, 답변을 어떻게 쓰는지는 여기 안 들어감. 그건
extraction 단계 문제라 따로 볼 사안).

카탈로그의 테마 전체(17개 + 기타)에 대해 "적극투자형 {테마} 테마"라는 동일한 형식의
질의를 만들고, 실제 벡터 검색 top-10을 pool로 뽑음 — 435개 전체를 보지 않고 이
pool 안에서만 관련 여부를 판단하므로(IR 평가에서 흔히 쓰는 pooling 방식), 나올 수
있는 지표도 그 한계 안에서 정의됨(compute_metrics.py 참고).

사용법:
    python -m eval.build_labeling_csv
    → eval/candidates_to_label.csv 생성. relevant 칸을 Y 또는 N으로 채운 뒤
      python -m eval.compute_metrics 실행.
"""

import csv
from pathlib import Path

from src.catalog.data import get_by_id, load_products
from src.db.vectorstore import get_vectorstore

EVAL_DIR = Path(__file__).resolve().parent
OUTPUT_CSV = EVAL_DIR / "candidates_to_label.csv"

TOP_K = 10
# 위험등급 필터링 효과를 배제하고 순수 테마 검색력만 보기 위해 투자성향은 하나로 고정함.
FIXED_RISK_PROFILE = "적극투자형"

FIELDNAMES = [
    "query_id",
    "query_text",
    "target_theme",
    "rank",
    "product_id",
    "product_name",
    "company",
    "risk_grade",
    "candidate_theme",
    "relevant",
]


def _themes() -> list[str]:
    return sorted({p["theme"] for p in load_products()})


def build() -> None:
    vectorstore = get_vectorstore()
    rows = []

    for query_id, theme in enumerate(_themes(), start=1):
        query_text = f"{FIXED_RISK_PROFILE} {theme} 테마"
        results = vectorstore.similarity_search(query_text, k=TOP_K)

        for rank, doc in enumerate(results, start=1):
            product_id = doc.metadata.get("id", "")
            catalog_entry = get_by_id(product_id)
            rows.append(
                {
                    "query_id": query_id,
                    "query_text": query_text,
                    "target_theme": theme,
                    "rank": rank,
                    "product_id": product_id,
                    "product_name": doc.metadata.get("product_name", ""),
                    "company": doc.metadata.get("company", ""),
                    "risk_grade": doc.metadata.get("risk_grade", ""),
                    "candidate_theme": catalog_entry["theme"] if catalog_entry else "",
                    "relevant": "",  # 채울 칸: Y 또는 N
                }
            )

    # 엑셀(Mac/Windows)에서 한글이 깨지지 않도록 BOM을 붙임.
    with OUTPUT_CSV.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)

    themes = _themes()
    print(f"{len(themes)}개 질의 × top-{TOP_K} = {len(rows)}행 생성: {OUTPUT_CSV}")
    print("relevant 칸을 Y 또는 N으로 채운 뒤 `python -m eval.compute_metrics`를 실행하세요.")


if __name__ == "__main__":
    build()
