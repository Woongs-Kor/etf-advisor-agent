"""products.json을 메모리에 올려 정확한 조회/필터/정렬에 씀.

임베딩(의미 검색)과 별개로, "이 상품 취급하나요", "보수 낮은 순으로", "위험등급
3등급 이하만" 같은 정확한 조회는 벡터 유사도가 아니라 이 구조화 데이터로
결정론적으로 처리함.
"""

import json
import re
from functools import lru_cache

import pandas as pd

from src.config import DATA_DIR, PRODUCTS_JSON

_SHORT_TERM_PERIODS = ["1w", "1m", "3m", "6m", "1y"]

# ETF는 crawl_etf_returns.py(네이버페이 증권, 1w 없음)가, 일반 펀드는
# crawl_fund_returns.py(운용사별, 1w 포함)가 각각 다른 접두어로 스냅샷을 쌓음.
# product_id가 서로 안 겹쳐서 두 결과를 그냥 합치면 됨.
_SNAPSHOT_PREFIXES = ["etf_returns_", "fund_returns_"]


# 투자성향별로 우선 검토할 위험등급 범위(포함). 숫자가 작을수록 고위험.
# 시스템 프롬프트(agent/prompts.py)에 안내문으로만 있던 걸 실제 필터링 로직으로 씀.
RISK_PROFILE_GRADE_RANGES: dict[str, tuple[int, int]] = {
    "안정형": (5, 6),
    "안정추구형": (4, 5),
    "위험중립형": (3, 4),
    "적극투자형": (2, 3),
    "공격투자형": (1, 2),
}

# 긴 기간(annual_return_pct)부터 짧은 기간(short_term_return_pct)까지 순서대로 나열.
# 요청한 기간 데이터가 없으면(상장·설정한 지 얼마 안 된 상품) 이 순서대로 내려가며
# 구할 수 있는 가장 긴 기간의 값으로 대체함.
PERIOD_FALLBACK_CHAIN: list[tuple[str, str]] = [
    ("10y", "annual"),
    ("7y", "annual"),
    ("5y", "annual"),
    ("3y", "annual"),
    ("1y", "annual"),
    ("6m", "short"),
    ("3m", "short"),
    ("1m", "short"),
    ("1w", "short"),
]


def resolve_period_return(
    annual_return_pct: dict, short_term_return_pct: dict, requested_period: str
) -> tuple[float | None, str | None]:
    """요청한 기간의 수익률을 찾되, 없으면 그보다 짧은 기간 중 구할 수 있는 가장
    긴 것으로 대체함. (실제 사용된 값, 실제 사용된 기간)을 반환하며, 아무 기간도
    없으면 (None, None)."""
    keys = [k for k, _ in PERIOD_FALLBACK_CHAIN]
    if requested_period not in keys:
        return None, None

    for period, source in PERIOD_FALLBACK_CHAIN[keys.index(requested_period) :]:
        value = (annual_return_pct if source == "annual" else short_term_return_pct).get(period)
        if value is not None:
            return value, period
    return None, None


def risk_grade_num(risk_grade: str | None) -> int | None:
    """'2등급' -> 2. 숫자가 작을수록 고위험, 클수록 안전."""
    match = re.search(r"\d+", risk_grade or "")
    return int(match.group()) if match else None


def _latest_snapshot(prefix: str) -> pd.DataFrame | None:
    """이 접두어로 쌓인 스냅샷 중 파일명의 날짜(YYYY-MM-DD)가 가장 최근인 것을 읽음.

    ISO 형식이라 문자열로 그대로 비교해도 날짜순 정렬과 일치함.
    """
    snapshots = list(DATA_DIR.glob(f"{prefix}*.xlsx"))
    if not snapshots:
        return None

    dated = [(m.group(1), p) for p in snapshots if (m := re.search(rf"{prefix}(\d{{4}}-\d{{2}}-\d{{2}})\.xlsx$", p.name))]
    if not dated:
        return None
    return pd.read_excel(max(dated)[1])


def _latest_short_term_returns() -> dict[str, dict[str, float | None]]:
    """크롤러들이 쌓아둔 스냅샷 중 소스별로 가장 최근 것만 읽어 합침.

    스냅샷이 하나도 없으면(크롤러를 아직 안 돌렸으면) 빈 dict를 반환 — 해당 상품은
    그냥 단기 수익률 없이(연평균 수익률만으로) 동작함.
    """
    merged: dict[str, dict[str, float | None]] = {}
    for prefix in _SNAPSHOT_PREFIXES:
        df = _latest_snapshot(prefix)
        if df is None:
            continue
        for _, row in df.iterrows():
            merged[str(row["product_id"])] = {
                period: row.get(period) if pd.notna(row.get(period)) else None for period in _SHORT_TERM_PERIODS
            }
    return merged


@lru_cache(maxsize=1)
def load_products() -> list[dict]:
    products = json.loads(PRODUCTS_JSON.read_text(encoding="utf-8"))
    short_term_returns = _latest_short_term_returns()
    for p in products:
        p["risk_grade_num"] = risk_grade_num(p["risk_grade"])
        p.setdefault("url", None)
        p["short_term_return_pct"] = short_term_returns.get(p["id"], {})
    return products


@lru_cache(maxsize=1)
def _products_by_id() -> dict[str, dict]:
    return {p["id"]: p for p in load_products()}


def get_by_id(product_id: str) -> dict | None:
    return _products_by_id().get(product_id)


def find_by_name(name: str) -> list[dict]:
    """상품명 부분 일치로 찾음 (취급 여부 확인용, 정확한 이름을 몰라도 됨)."""
    needle = name.strip().replace(" ", "")
    return [
        p
        for p in load_products()
        if needle and needle in p["product_name"].replace(" ", "")
    ]
