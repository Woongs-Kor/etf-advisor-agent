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

Precision@k와 MRR은 이항(성공/실패)이 아니라 0~1 사이 여러 값을 갖는 지표라
Wilson 공식을 그대로 쓸 수 없음 — 대신 부트스트랩(재표집)으로 신뢰구간을 냄:
질의 18개를 복원추출로 다시 뽑아 평균을 계산하는 걸 수천 번 반복해서 나오는
분포의 2.5~97.5 백분위 구간을 신뢰구간으로 씀. 분포 모양을 가정하지 않아도
되는 게 장점이지만, n=18이라는 표본 자체가 작다는 한계는 그대로 반영됨(구간이
넓게 나올 수 있음).

사용법:
    python -m eval.compute_metrics
"""

import csv
import math
import random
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


def bootstrap_ci(
    values: list[float], n_iterations: int = 10000, ci: float = 0.95, seed: int = 42
) -> tuple[float, float]:
    """단순 평균(mean)의 부트스트랩 신뢰구간.

    values(질의별 지표 값)에서 같은 개수만큼 복원추출을 n_iterations번 반복해
    매번 평균을 계산하고, 그 평균들의 분포에서 하위/상위 백분위를 잘라 신뢰구간으로
    씀(percentile method). seed를 고정해 재실행해도 같은 결과가 나오게 함.
    """
    n = len(values)
    if n == 0:
        return (0.0, 0.0)

    rng = random.Random(seed)
    means = []
    for _ in range(n_iterations):
        resample = [values[rng.randrange(n)] for _ in range(n)]
        means.append(sum(resample) / n)
    means.sort()

    lo_idx = int((1 - ci) / 2 * n_iterations)
    hi_idx = int((1 + ci) / 2 * n_iterations) - 1
    return (means[lo_idx], means[hi_idx])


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
    precisions = [q["precision_at_k"] for q in per_query]
    reciprocal_ranks = [q["reciprocal_rank"] for q in per_query]

    mean_precision = sum(precisions) / n
    precision_lo, precision_hi = bootstrap_ci(precisions)

    hits = sum(1 for q in per_query if q["hit"])
    hit_rate = hits / n
    hit_lo, hit_hi = wilson_ci(hits, n)

    mean_rr = sum(reciprocal_ranks) / n
    rr_lo, rr_hi = bootstrap_ci(reciprocal_ranks)

    print("=== 테마별 결과 ===")
    print(f"{'테마':<24} {'Precision@k':>12} {'Hit':>5} {'RR':>6}")
    for q in sorted(per_query, key=lambda q: q["precision_at_k"]):
        print(f"{q['theme']:<24} {q['precision_at_k']:>11.2f}  {'Y' if q['hit'] else 'N':>4} {q['reciprocal_rank']:>6.2f}")

    print("\n=== 전체 요약 ===")
    print(f"질의 수: {n}")
    print(f"평균 Precision@k: {mean_precision:.3f}, 95% CI [{precision_lo:.3f}, {precision_hi:.3f}] (부트스트랩)")
    print(f"Hit Rate@k: {hit_rate:.3f} ({hits}/{n}), 95% CI [{hit_lo:.3f}, {hit_hi:.3f}] (Wilson)")
    print(f"MRR: {mean_rr:.3f}, 95% CI [{rr_lo:.3f}, {rr_hi:.3f}] (부트스트랩)")

    with REPORT_CSV.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=["query_id", "theme", "precision_at_k", "hit", "reciprocal_rank"])
        writer.writeheader()
        writer.writerows(per_query)
    print(f"\n테마별 상세 결과 저장: {REPORT_CSV}")


if __name__ == "__main__":
    compute()
