"""네이버페이 증권에서 ETF 108개의 상세페이지 url과 단기 수익률(1개월/3개월/6개월/1년)을
가져옴. 일반 펀드 327개는 표준코드 매칭이 더 까다로워서 나중 단계로 미룸.

두 가지를 서로 다르게 저장함:
- url(네이버 상세페이지 링크)은 한 번 확정되면 안 바뀌는 정보라 products.json에 직접
  덮어씀.
- 단기 수익률은 시점마다 값이 달라지므로 덮어쓰지 않고, 실행할 때마다 번호가 붙는 새
  스냅샷 파일(data/etf_returns_1.xlsx, _2.xlsx, ...)로 저장함. 정기적으로 이 스크립트를
  다시 돌리면 최신 스냅샷이 하나씩 늘어나고, catalog/data.py는 그중 가장 최근 파일만
  읽어서 씀.
"""

import json
import re
import time
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
PRODUCTS_JSON = DATA_DIR / "products.json"

NAVER_ETF_LIST_URL = "https://finance.naver.com/api/sise/etfItemList.nhn"
NAVER_ETF_DETAIL_URL = "https://finance.naver.com/item/main.naver?code={code}"
HEADERS = {"User-Agent": "Mozilla/5.0"}
REQUEST_DELAY_SEC = 0.3

_SUFFIX_RE = re.compile(r"증권.{0,2}상장지수.{0,2}투자신탁")
_STRIP_RE = re.compile(r"[\[\]()\s]")

# 이름 정규화 후 부분일치로 자동 매칭이 안 되는 소수(약 7건)는 상품명과 네이버 표기가
# 달라서임(예: "나스닥바이오" vs 네이버의 "미국나스닥바이오"). 이런 건 확인 후 직접 채움.
MANUAL_CODE_OVERRIDES = {
    "ETF-0104": "203780",  # TIGER 미국나스닥바이오
    "ETF-0168": "276990",  # KODEX 글로벌로봇(합성)
    "ETF-0347": "459580",  # KODEX CD금리액티브(합성)
    "ETF-0368": "437080",  # KODEX 미국종합채권ESG액티브(H)
    "ETF-0376": "0133E0",  # TIGER 차이나증권 (NXT 상장분이라 코드가 6자리 숫자가 아님)
    "ETF-0395": "114820",  # TIGER 국채3년
    "ETF-0402": "484790",  # KODEX 미국30년국채액티브(H)
}

PERIOD_LABEL_TO_KEY = {
    "1개월 수익률": "1m",
    "3개월 수익률": "3m",
    "6개월 수익률": "6m",
    "1년 수익률": "1y",
}


def _normalize(name: str) -> str:
    name = _SUFFIX_RE.sub("", name)
    return _STRIP_RE.sub("", name)


def _fetch_naver_etf_list() -> list[dict]:
    response = requests.get(NAVER_ETF_LIST_URL, headers=HEADERS, timeout=15)
    response.raise_for_status()
    return response.json()["result"]["etfItemList"]


def match_codes(etf_products: list[dict], naver_items: list[dict]) -> dict[str, str]:
    """상품 id -> 네이버 종목코드. 정규화한 이름의 부분일치로 찾고, 실패하면 수동 매핑을 씀."""
    candidates = [(_normalize(it["itemname"]), it["itemcode"]) for it in naver_items]

    matched: dict[str, str] = {}
    for product in etf_products:
        pname = _normalize(product["product_name"])
        code = next((c for cand, c in candidates if cand and cand in pname), None)
        if code is None:
            code = MANUAL_CODE_OVERRIDES.get(product["id"])
        if code:
            matched[product["id"]] = code
    return matched


def fetch_period_returns(code: str) -> dict[str, float | None]:
    """1개월/3개월/6개월/1년 수익률을 상세페이지 표에서 읽음. 표가 없으면 전부 None."""
    url = NAVER_ETF_DETAIL_URL.format(code=code)
    response = requests.get(url, headers=HEADERS, timeout=15)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")

    result: dict[str, float | None] = {"1m": None, "3m": None, "6m": None, "1y": None}
    table = soup.find("table", summary="1개월 수익률 정보")
    if table is None:
        return result

    for row in table.find_all("tr"):
        th, td = row.find("th"), row.find("td")
        if th is None or td is None:
            continue
        key = PERIOD_LABEL_TO_KEY.get(th.get_text(strip=True))
        if key is None:
            continue
        value_text = td.get_text(strip=True).replace("%", "").replace("+", "")
        try:
            result[key] = float(value_text)
        except ValueError:
            pass
    return result


def _next_snapshot_path() -> Path:
    existing = list(DATA_DIR.glob("etf_returns_*.xlsx"))
    numbers = [int(m.group(1)) for p in existing if (m := re.search(r"etf_returns_(\d+)\.xlsx$", p.name))]
    return DATA_DIR / f"etf_returns_{max(numbers, default=0) + 1}.xlsx"


def run() -> None:
    products = json.loads(PRODUCTS_JSON.read_text(encoding="utf-8"))
    etf_products = [p for p in products if p["is_etf"]]

    print(f"ETF {len(etf_products)}개 중 네이버 종목코드 매칭 중...")
    naver_items = _fetch_naver_etf_list()
    code_map = match_codes(etf_products, naver_items)
    print(f"매칭 완료: {len(code_map)}/{len(etf_products)}")

    unmatched = [p["product_name"] for p in etf_products if p["id"] not in code_map]
    if unmatched:
        print("매칭 실패(MANUAL_CODE_OVERRIDES에 직접 추가 필요):")
        for name in unmatched:
            print(" -", name)

    by_id = {p["id"]: p for p in products}
    for product_id, code in code_map.items():
        by_id[product_id]["url"] = NAVER_ETF_DETAIL_URL.format(code=code)
    PRODUCTS_JSON.write_text(json.dumps(products, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"products.json에 url {len(code_map)}건 반영")

    rows = []
    for i, (product_id, code) in enumerate(code_map.items(), start=1):
        returns = fetch_period_returns(code)
        rows.append({"product_id": product_id, "naver_code": code, **returns})
        print(f"  수익률 수집 {i}/{len(code_map)}: {product_id}")
        time.sleep(REQUEST_DELAY_SEC)

    snapshot_path = _next_snapshot_path()
    pd.DataFrame(rows).to_excel(snapshot_path, index=False)
    print(f"단기 수익률 스냅샷 저장: {snapshot_path}")


if __name__ == "__main__":
    run()
