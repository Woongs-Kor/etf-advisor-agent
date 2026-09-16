"""운영 벡터DB의 415/435개 상품이 "테마" 키워드 없이 임베딩되어 있던 문제를
고치기 전/후를 비교함.

"고치기 전" 숫자는 eval/candidates_to_label.csv 자체에서 나옴 — 이 CSV가
바로 스테일(테마 없이 임베딩된) 상태의 운영 컬렉션을 질의해서 만든 것이기
때문에, eval/compute_metrics.py 결과가 곧 "before"임.

"고치기 후" 숫자는 지금(테마 포함으로 재임베딩된) 운영 컬렉션에 같은 18개
질의를 다시 던져서 새로 얻은 top-10을, 같은 gold 라벨(겹치는 조합은 그대로
재사용, 새로 나온 후보는 라벨이 없으니 보수적으로 미관련 처리)로 채점함.

사용법:
    python -m experiments.theme_fix_before_after
"""

import csv
import math
from pathlib import Path

from src.catalog.data import load_products
from src.db.vectorstore import get_vectorstore

EVAL_DIR = Path(__file__).resolve().parent.parent / "eval"
LABELED_CSV = EVAL_DIR / "candidates_to_label.csv"
DELTA_CSV = EVAL_DIR / "delta_candidates_to_label.csv"

TOP_K = 10
FIXED_RISK_PROFILE = "적극투자형"


def _themes() -> list[str]:
    return sorted({p["theme"] for p in load_products()})


def _load_gold_labels() -> dict[tuple[str, str], bool]:
    with LABELED_CSV.open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    gold = {(r["target_theme"], r["product_id"]): r["relevant"].strip().upper() == "Y" for r in rows}

    # 델타 CSV(테마 버그 수정 후 새로 나온 후보)가 라벨링돼 있으면 합침 —
    # 라벨링 전이면(relevant 칸이 비어있으면) 그 행은 건너뜀(여전히 미라벨 취급).
    if DELTA_CSV.exists():
        with DELTA_CSV.open(encoding="utf-8-sig") as f:
            delta_rows = list(csv.DictReader(f))
        labeled_delta = [r for r in delta_rows if r["relevant"].strip().upper() in ("Y", "N")]
        gold.update(
            {(r["target_theme"], r["product_id"]): r["relevant"].strip().upper() == "Y" for r in labeled_delta}
        )
        if labeled_delta:
            print(f"델타 라벨 {len(labeled_delta)}/{len(delta_rows)}건 반영함")

    return gold


def _before_metrics_from_csv() -> dict:
    with LABELED_CSV.open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    by_query: dict[str, list[dict]] = {}
    for r in rows:
        by_query.setdefault(r["query_id"], []).append(r)

    per_query = []
    for query_rows in by_query.values():
        query_rows.sort(key=lambda r: int(r["rank"]))
        flags = [r["relevant"].strip().upper() == "Y" for r in query_rows]
        per_query.append(_query_metrics(flags))

    return _aggregate(per_query)


def _query_metrics(flags: list[bool]) -> dict:
    k = len(flags)
    num_relevant = sum(flags)
    rr = 0.0
    for rank, is_rel in enumerate(flags, start=1):
        if is_rel:
            rr = 1 / rank
            break
    return {"precision_at_k": num_relevant / k if k else 0.0, "hit": num_relevant > 0, "rr": rr}


def wilson_ci(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    phat = successes / n
    denom = 1 + z**2 / n
    center = phat + z**2 / (2 * n)
    margin = z * math.sqrt(phat * (1 - phat) / n + z**2 / (4 * n**2))
    return ((center - margin) / denom, (center + margin) / denom)


def _aggregate(per_query: list[dict]) -> dict:
    n = len(per_query)
    hits = sum(1 for q in per_query if q["hit"])
    lo, hi = wilson_ci(hits, n)
    return {
        "precision": sum(q["precision_at_k"] for q in per_query) / n,
        "hit_rate": hits / n,
        "hit_rate_ci": (lo, hi),
        "mrr": sum(q["rr"] for q in per_query) / n,
    }


def _after_metrics_from_live_store(gold: dict[tuple[str, str], bool]) -> tuple[dict, int]:
    store = get_vectorstore()
    themes = _themes()

    per_query = []
    unlabeled_count = 0
    for theme in themes:
        query_text = f"{FIXED_RISK_PROFILE} {theme} 테마"
        hits = store.similarity_search(query_text, k=TOP_K)
        product_ids = [doc.metadata.get("parent_id") or doc.metadata.get("id", "") for doc in hits]

        flags = []
        for pid in product_ids:
            label = gold.get((theme, pid))
            if label is None:
                unlabeled_count += 1
                flags.append(False)
            else:
                flags.append(label)

        per_query.append(_query_metrics(flags))

    return _aggregate(per_query), unlabeled_count


def run() -> None:
    gold = _load_gold_labels()

    before = _before_metrics_from_csv()
    after, unlabeled = _after_metrics_from_live_store(gold)

    print("=== 테마 키워드 누락 버그 수정 전/후 (실제 운영 컬렉션, gold 라벨 기준) ===\n")
    for label, m in [("BEFORE (테마 없이 임베딩, 415/435개 스테일)", before), ("AFTER (테마 포함, 재임베딩 완료)", after)]:
        lo, hi = m["hit_rate_ci"]
        print(f"[{label}]")
        print(f"  Precision@{TOP_K} = {m['precision']:.3f}")
        print(f"  Hit Rate@{TOP_K}  = {m['hit_rate']:.3f}  (95% CI [{lo:.3f}, {hi:.3f}])")
        print(f"  MRR          = {m['mrr']:.3f}")
        print()

    print(f"(AFTER 채점 시 라벨 없는 신규 후보 {unlabeled}건은 보수적으로 미관련 처리 — 실제 개선폭은 이보다 클 수 있음)")
    print(f"\nPrecision@{TOP_K} 변화: {before['precision']:.3f} → {after['precision']:.3f} ({after['precision']-before['precision']:+.3f})")
    print(f"Hit Rate@{TOP_K} 변화: {before['hit_rate']:.3f} → {after['hit_rate']:.3f} ({after['hit_rate']-before['hit_rate']:+.3f})")
    print(f"MRR 변화: {before['mrr']:.3f} → {after['mrr']:.3f} ({after['mrr']-before['mrr']:+.3f})")


if __name__ == "__main__":
    run()
