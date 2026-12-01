"""Npay 증권(stock.naver.com) ETF 상세페이지의 구성종목(상위 10개)을 가져옴.

products.json의 url(crawl_etf_returns.py가 채워둠, finance.naver.com/item/main.naver?
code=... 형식)에서 종목코드만 뽑아, stock.naver.com이 내부적으로 호출하는 JSON API를
직접 씀. 예전엔 그 url이 가리키는 페이지를 서버 렌더링 HTML로 받아 직접 파싱했는데,
Naver가 finance.naver.com/item/main.naver를 stock.naver.com으로 리다이렉트하도록
바꾸면서 그 페이지가 전부 클라이언트 사이드 렌더링(JS)으로 바뀌어 정적 HTML
파싱이 더 이상 안 통함(2026-09 확인). 대신 그 페이지가 화면을 그릴 때 자체적으로
호출하는 ETFComponent API를 바로 호출함 — 인증 없이 공개 응답을 줌.

별도로 쌓아두지 않고 클릭할 때 그때그때 최신 값을 받아옴(구성종목은 매일 바뀌는
데이터라 스냅샷으로 쌓아둘 이유가 딱히 없음).
"""

import re

import requests

HEADERS = {"User-Agent": "Mozilla/5.0"}

_CODE_RE = re.compile(r"code=(\d+)")

MAX_HOLDINGS = 10


def _extract_code(url: str) -> str | None:
    match = _CODE_RE.search(url)
    return match.group(1) if match else None


def fetch_holdings(url: str) -> list[dict]:
    code = _extract_code(url)
    if code is None:
        return []

    response = requests.get(
        f"https://stock.naver.com/api/domestic/detail/{code}/ETFComponent",
        headers=HEADERS,
        timeout=15,
    )
    response.raise_for_status()
    components = response.json()

    holdings = []
    for item in components:
        name = (item.get("componentName") or "").strip()
        if not name:
            continue
        try:
            weight_pct = float(item["weight"])
        except (KeyError, TypeError, ValueError):
            weight_pct = None
        holdings.append({"name": name, "weight_pct": weight_pct})

    # API 응답이 보통 비중 내림차순이지만, 순서를 보장하진 않으므로 직접 정렬함
    # (비중 없는 항목은 맨 뒤로).
    holdings.sort(key=lambda h: h["weight_pct"] if h["weight_pct"] is not None else float("-inf"), reverse=True)
    return holdings[:MAX_HOLDINGS]
