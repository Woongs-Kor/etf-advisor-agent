"""네이버페이 증권 ETF 상세페이지에서 구성종목(상위 10개)을 가져옴.

products.json의 url(crawl_etf_returns.py가 채워둠)을 그대로 이용함 — 별도로
쌓아두지 않고 클릭할 때 그때그때 최신 값을 받아옴(구성종목은 매일 바뀌는 데이터라
스냅샷으로 쌓아둘 이유가 딱히 없음).

채권형 ETF는 종목명이 <a>가 아니라 <span>으로 나오고, 합성/파생형 ETF는 주식수·
구성비중 칸이 "-"로 비어 있는 경우가 있어(네이버 페이지 자체의 안내: "일부 유형의
ETF는 그 특성상 주식수 및 구성비중 제공이 어려울 수 있음") 태그 종류에 상관없이
텍스트만 뽑고, "-"는 None으로 처리함.
"""

import requests
from bs4 import BeautifulSoup

HEADERS = {"User-Agent": "Mozilla/5.0"}


def fetch_holdings(url: str) -> list[dict]:
    response = requests.get(url, headers=HEADERS, timeout=15)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")

    section = soup.find("div", class_="etf_asset")
    if section is None:
        return []

    holdings = []
    for row in section.select("table tbody tr"):
        name_cell = row.select_one("td.ctg")
        weight_cell = row.select_one("td.per")
        if name_cell is None or weight_cell is None:
            continue

        name = name_cell.get_text(strip=True)
        if not name:
            continue

        weight_text = weight_cell.get_text(strip=True).replace("%", "")
        try:
            weight_pct = float(weight_text)
        except ValueError:
            weight_pct = None

        holdings.append({"name": name, "weight_pct": weight_pct})

    return holdings
