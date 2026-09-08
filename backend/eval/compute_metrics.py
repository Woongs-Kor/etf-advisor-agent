"""build_labeling_csv.py로 만들고 사람이 직접 라벨링한 candidates_to_label.csv를
읽어 검색 품질을 채점함.

Recall@k는 안 씀 — top-k(pool) 밖의 관련 상품은 애초에 사람이 보지도 못했으니
"전체 관련 상품 수"라는 분모 자체가 정의가 안 됨(이게 pooling 평가 방식의 본질적
한계임). 대신 pool 안에서 잘 정의되는 지표만 씀:

- Precision@k    top-10 중 실제로 관련 있다고 표시한 비율
- Hit Rate@k     top-10 안에 관련 상품이 "하나라도" 있었는지(Y/N) — 질의 전체 성공률
- MRR            관련 상품이 처음 등장한 순위의 역수 평균 (1위=1.0, 10위=0.1, 없으면 0)

Hit Rate는 질의 단위 이항(성공/실패) 지표라, 전체 평균에 대해 Wilson 신뢰구간도
같이 계산함 — 질의 수(18개)가 많지 않아 정규근사보다 안정적임.

사용법:
    python -m eval.compute_metrics
"""

import csv
import math
from collections import defaultdict
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
LABELED_CSV = EVAL_DIR / "candidates_to_label.csv"
REPORT_CSV = EVAL_DIR / "report_by_theme.csv"


def _load_rows() -> list[dict]:
    if not LABELED_CSV.exists():
        raise SystemExit(f"{LABELED_CSV}가 없습니다. 먼저 `python -m eval.build_labeling_csv`를 실행하세요.")
    with LABELED_CSV.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def wilson_ci(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """이항 비율의 Wilson score 신뢰구간. n이 작을 때 정규근사보다 안정적임."""
    if n == 0:
        return (0.0, 0.0)
    phat = successes / n
    denom = 1 + z**2 / n
    center = phat + z**2 / (2 * n)
    margin = z * math.sqrt(phat * (1 - phat) / n + z**2 / (4 * n**2))
    return ((center - margin) / denom, (center + margin) / denom)


def compute() -> None:
    rows = _load_rows()

    unlabeled = [r for r in rows if r["relevant"].strip().upper() not in ("Y", "N")]
    if unlabeled:
        print(f"주의: {len(unlabeled)}행이 아직 라벨링 안 됨(Y/N 아님) — 미관련(N)으로 취급함.\n")

    by_query: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_query[r["query_id"]].append(r)

    per_query = []
    for query_id, query_rows in by_query.items():
        query_rows.sort(key=lambda r: int(r["rank"]))
        flags = [r["relevant"].strip().upper() == "Y" for r in query_rows]
        k = len(flags)
        num_relevant = sum(flags)

        reciprocal_rank = 0.0
        for rank, is_relevant in enumerate(flags, start=1):
            if is_relevant:
                reciprocal_rank = 1 / rank
                break

        per_query.append(
            {
                "query_id": query_id,
                "theme": query_rows[0]["target_theme"],
                "precision_at_k": num_relevant / k if k else 0.0,
                "hit": num_relevant > 0,
                "reciprocal_rank": reciprocal_rank,
            }
        )

    n = len(per_query)
    mean_precision = sum(q["precision_at_k"] for q in per_query) / n
    hits = sum(1 for q in per_query if q["hit"])
    hit_rate = hits / n
    hit_lo, hit_hi = wilson_ci(hits, n)
    mean_rr = sum(q["reciprocal_rank"] for q in per_query) / n

    print("=== 테마별 결과 ===")
    print(f"{'테마':<24} {'Precision@k':>12} {'Hit':>5} {'RR':>6}")
    for q in sorted(per_query, key=lambda q: q["precision_at_k"]):
        print(f"{q['theme']:<24} {q['precision_at_k']:>11.2f}  {'Y' if q['hit'] else 'N':>4} {q['reciprocal_rank']:>6.2f}")

    print("\n=== 전체 요약 ===")
    print(f"질의 수: {n}")
    print(f"평균 Precision@k: {mean_precision:.3f}")
    print(f"Hit Rate@k: {hit_rate:.3f} ({hits}/{n}), 95% CI [{hit_lo:.3f}, {hit_hi:.3f}] (Wilson)")
    print(f"MRR: {mean_rr:.3f}")

    with REPORT_CSV.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=["query_id", "theme", "precision_at_k", "hit", "reciprocal_rank"])
        writer.writeheader()
        writer.writerows(per_query)
    print(f"\n테마별 상세 결과 저장: {REPORT_CSV}")


if __name__ == "__main__":
    compute()
