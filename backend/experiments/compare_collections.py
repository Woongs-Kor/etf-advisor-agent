"""컬렉션 A(gwangju_etf_products, 운영 중, 단일 테마 텍스트)와 컬렉션
B(gwangju_etf_products_multitheme, 다중 테마 텍스트)를 같은 18개 테마 질의로
비교함. 운영 컬렉션(A)은 조회만 하고 전혀 변경하지 않음.

정답 기준을 두 가지 같이 씀:
1. gold(사람 라벨) — eval/candidates_to_label.csv에 이미 라벨링된 (테마, 상품)
   조합은 그 라벨을 그대로 재사용함. 컬렉션 B에서 새로 나온, 아직 라벨 없는
   상품은 "unlabeled"로 따로 세고 보수적으로 미관련(0)으로 처리함 — 그래서
   컬렉션 B의 gold 기준 점수는 실제보다 낮게 나올 수 있는 하한선(lower bound)
   임. unlabeled 개수를 같이 출력하니, 필요하면 그 상품들만 추가로 라벨링해서
   더 정확히 확인할 수 있음.
2. proxy(카탈로그 테마 일치) — A는 단일 테마, B는 다중 테마 리스트 중 하나라도
   질의 테마와 같으면 관련 처리. 라벨링 공백 없이 전체를 다 채점함.

사용법:
    python -m experiments.compare_collections
"""

import csv
import math
from collections import defaultdict
from pathlib import Path

from langchain_postgres import PGVector

from experiments.build_multitheme_collection import MULTI_THEME_COLLECTION
from experiments.multi_theme import classify_themes_multi
from src.agent.llm import get_embeddings
from src.catalog.data import get_by_id, load_products
from src.config import load_settings
from src.db.vectorstore import COLLECTION_NAME, get_vectorstore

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

    if DELTA_CSV.exists():
        with DELTA_CSV.open(encoding="utf-8-sig") as f:
            delta_rows = list(csv.DictReader(f))
        labeled_delta = [r for r in delta_rows if r["relevant"].strip().upper() in ("Y", "N")]
        gold.update(
            {(r["target_theme"], r["product_id"]): r["relevant"].strip().upper() == "Y" for r in labeled_delta}
        )

    return gold


def wilson_ci(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    phat = successes / n
    denom = 1 + z**2 / n
    center = phat + z**2 / (2 * n)
    margin = z * math.sqrt(phat * (1 - phat) / n + z**2 / (4 * n**2))
    return ((center - margin) / denom, (center + margin) / denom)


def _multi_theme_store() -> PGVector:
    settings = load_settings()
    return PGVector(
        embeddings=get_embeddings(),
        collection_name=MULTI_THEME_COLLECTION,
        connection=settings.database_url,
        use_jsonb=True,
    )


_search_cache: dict[tuple[int, str], list[str]] = {}


def _search(store: PGVector, query_text: str) -> list[str]:
    """검색 결과에서 원본 상품 id 리스트만 뽑음(청크로 나뉜 경우 parent_id로 복원).

    같은 (컬렉션, 질의) 조합이 targeted 체크에서 여러 상품에 걸쳐 반복 조회되니,
    임베딩 호출을 아끼기 위해 결과를 캐싱함.
    """
    cache_key = (id(store), query_text)
    if cache_key in _search_cache:
        return _search_cache[cache_key]

    hits = store.similarity_search(query_text, k=TOP_K)
    ids = [doc.metadata.get("parent_id") or doc.metadata.get("id", "") for doc in hits]
    _search_cache[cache_key] = ids
    return ids


def _is_proxy_relevant(product_id: str, theme: str, multi: bool) -> bool:
    entry = get_by_id(product_id)
    if entry is None:
        return False
    if multi:
        return theme in classify_themes_multi(entry["product_name"], entry["product_type"])
    return entry["theme"] == theme


def _score_collection(store: PGVector, themes: list[str], gold: dict[tuple[str, str], bool], multi: bool) -> dict:
    per_query_proxy = []
    per_query_gold = []
    unlabeled_count = 0
    per_theme: dict[str, dict] = {}

    for theme in themes:
        query_text = f"{FIXED_RISK_PROFILE} {theme} 테마"
        product_ids = _search(store, query_text)

        proxy_flags = [_is_proxy_relevant(pid, theme, multi) for pid in product_ids]
        gold_flags = []
        for pid in product_ids:
            label = gold.get((theme, pid))
            if label is None:
                unlabeled_count += 1
                gold_flags.append(False)  # 보수적으로 미관련 처리
            else:
                gold_flags.append(label)

        def _metrics(flags: list[bool]) -> dict:
            k = len(flags)
            num_relevant = sum(flags)
            rr = 0.0
            for rank, is_rel in enumerate(flags, start=1):
                if is_rel:
                    rr = 1 / rank
                    break
            return {"precision_at_k": num_relevant / k if k else 0.0, "hit": num_relevant > 0, "rr": rr}

        proxy_m = _metrics(proxy_flags)
        gold_m = _metrics(gold_flags)
        per_query_proxy.append(proxy_m)
        per_query_gold.append(gold_m)
        per_theme[theme] = {"proxy": proxy_m, "gold": gold_m}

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

    return {
        "proxy": _aggregate(per_query_proxy),
        "gold": _aggregate(per_query_gold),
        "unlabeled_count": unlabeled_count,
        "per_theme": per_theme,
    }


def _targeted_multi_theme_check(store_a: PGVector, store_b: PGVector, themes: list[str]) -> None:
    """테마가 2개 이상으로 늘어난 상품들이, 새로 얻은 테마로 검색했을 때 B에서는
    나타나고 A에서는 안 나타나던 게 실제로 생기는지 확인함(다중 테마 텍스트가
    "고치려던 문제"를 진짜로 고쳤는지에 대한 직접적인 증거)."""
    products = load_products()
    newly_surfaced = 0
    already_present = 0
    still_missing = 0
    examples = []

    for p in products:
        multi = classify_themes_multi(p["product_name"], p["product_type"])
        added_themes = [t for t in multi if t != p["theme"] and t in themes]
        for theme in added_themes:
            query_text = f"{FIXED_RISK_PROFILE} {theme} 테마"
            in_a = p["id"] in _search(store_a, query_text)
            in_b = p["id"] in _search(store_b, query_text)
            if in_b and not in_a:
                newly_surfaced += 1
                if len(examples) < 5:
                    examples.append((p["product_name"], theme))
            elif in_a and in_b:
                already_present += 1
            elif not in_a and not in_b:
                still_missing += 1

    print("\n=== 다중 테마로 새로 얻은 테마 기준, A vs B 비교 ===")
    print(f"B에서 새로 나타남(A에는 없었음): {newly_surfaced}건")
    print(f"원래도 top-10에 있었음(A, B 둘 다): {already_present}건")
    print(f"그래도 top-10에 없음(둘 다 미검출): {still_missing}건")
    for name, theme in examples:
        print(f"  예) {name} → '{theme}' 질의에서 새로 검출됨")


def compare() -> None:
    themes = _themes()
    gold = _load_gold_labels()

    store_a = get_vectorstore()
    store_b = _multi_theme_store()

    print(f"컬렉션 A = {COLLECTION_NAME} (운영 중, 단일 테마)")
    print(f"컬렉션 B = {MULTI_THEME_COLLECTION} (실험용, 다중 테마)\n")

    result_a = _score_collection(store_a, themes, gold, multi=False)
    result_b = _score_collection(store_b, themes, gold, multi=True)

    print("=== 테마별 비교 (proxy 기준 precision@k / gold 기준 precision@k) ===")
    print(f"{'테마':<24} {'A-proxy':>8} {'B-proxy':>8} {'A-gold':>8} {'B-gold':>8}  회귀?")
    for theme in themes:
        a_t, b_t = result_a["per_theme"][theme], result_b["per_theme"][theme]
        a_proxy, b_proxy = a_t["proxy"]["precision_at_k"], b_t["proxy"]["precision_at_k"]
        a_gold, b_gold = a_t["gold"]["precision_at_k"], b_t["gold"]["precision_at_k"]
        regressed = "⚠️ B<A" if (b_proxy < a_proxy - 1e-9 or b_gold < a_gold - 1e-9) else ""
        print(f"{theme:<24} {a_proxy:>8.2f} {b_proxy:>8.2f} {a_gold:>8.2f} {b_gold:>8.2f}  {regressed}")

    print("\n=== 전체 요약 ===")
    for label, result in [("A (운영, 단일 테마)", result_a), ("B (실험, 다중 테마)", result_b)]:
        proxy, gold_m = result["proxy"], result["gold"]
        print(f"\n[{label}]")
        print(
            f"  proxy — precision@k={proxy['precision']:.3f}  hit_rate={proxy['hit_rate']:.3f}  mrr={proxy['mrr']:.3f}"
        )
        lo, hi = gold_m["hit_rate_ci"]
        print(
            f"  gold  — precision@k={gold_m['precision']:.3f}  hit_rate={gold_m['hit_rate']:.3f} "
            f"(95% CI [{lo:.3f}, {hi:.3f}])  mrr={gold_m['mrr']:.3f}"
            f"  (라벨 없는 신규 후보 {result['unlabeled_count']}건은 보수적으로 미관련 처리)"
        )

    _targeted_multi_theme_check(store_a, store_b, themes)


if __name__ == "__main__":
    compare()
