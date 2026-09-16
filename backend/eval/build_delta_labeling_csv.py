"""테마 키워드 누락 버그를 고친 뒤(운영 컬렉션 재임베딩), 같은 18개 질의를 다시
돌리면 top-10 후보가 일부 바뀜 — 이미 candidates_to_label.csv에 라벨이 있는
조합은 그대로 재사용하고, 새로 나온(아직 라벨 없는) 조합만 추가로 뽑아서
별도 CSV로 만듦. 전체를 다시 라벨링할 필요 없이 "델타"만 채우면 됨.

사용법:
    python -m eval.build_delta_labeling_csv
    → eval/delta_candidates_to_label.csv 생성. relevant 칸을 Y/N으로 채운 뒤
      python -m experiments.theme_fix_before_after 를 다시 실행하면
      (candidates_to_label.csv + delta_candidates_to_label.csv를 합쳐서) 라벨
      공백 없는 진짜 before/after 비교가 나옴.
"""

import csv
from pathlib import Path

from src.catalog.data import get_by_id, load_products
from src.db.vectorstore import get_vectorstore

EVAL_DIR = Path(__file__).resolve().parent
ORIGINAL_CSV = EVAL_DIR / "candidates_to_label.csv"
OUTPUT_CSV = EVAL_DIR / "delta_candidates_to_label.csv"

TOP_K = 10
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


def _already_labeled() -> set[tuple[str, str]]:
    with ORIGINAL_CSV.open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    return {(r["target_theme"], r["product_id"]) for r in rows}


def build() -> None:
    store = get_vectorstore()
    labeled = _already_labeled()
    rows = []

    for query_id, theme in enumerate(_themes(), start=1):
        query_text = f"{FIXED_RISK_PROFILE} {theme} 테마"
        hits = store.similarity_search(query_text, k=TOP_K)

        for rank, doc in enumerate(hits, start=1):
            product_id = doc.metadata.get("parent_id") or doc.metadata.get("id", "")
            if (theme, product_id) in labeled:
                continue  # 이미 라벨 있음 — 델타에 안 넣음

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
                    "relevant": "",
                }
            )

    with OUTPUT_CSV.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)

    print(f"신규(라벨 없는) 후보 {len(rows)}건 생성: {OUTPUT_CSV}")
    print("relevant 칸을 Y 또는 N으로 채운 뒤 `python -m experiments.theme_fix_before_after`를 다시 실행하세요.")


if __name__ == "__main__":
    build()
