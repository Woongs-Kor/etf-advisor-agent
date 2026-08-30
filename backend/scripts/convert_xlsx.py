"""input.xlsx(광주은행 DC형 퇴직연금 원리금비보장상품 현황)를 상품별 Markdown +
전체 JSON으로 변환함.

원본은 금융감독원 통합연금포털류 공시 포맷으로, 상단에 조회조건/제목 행이 섞여 있고
헤더가 두 줄(연평균 수익률이 1/3/5/7/10년으로 병합)이라 header=None으로 읽은 뒤
직접 위치 기준으로 파싱함. 상품유형은 ETF(상품명에 "상장지수" 포함)와 일반
펀드/TDF가 섞여 있어, is_etf 필드로 구분만 해두고 필터링은 하지 않음(전체 435건
그대로 사용하기로 함).

산출물:
- data/products.json      전체 상품 구조화 데이터 (정확한 수치 필터링용)
- data/products/*.md      상품별 Markdown (의미 검색/임베딩용)
"""

import json
import re
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
INPUT_XLSX = PROJECT_ROOT / "input.xlsx"
DATA_DIR = PROJECT_ROOT / "data"
PRODUCTS_MD_DIR = DATA_DIR / "products"

# 원본 시트의 실제 데이터는 9번째 행(0-index 8)부터 시작하고, 컬럼은 위치로 고정되어 있음.
DATA_START_ROW = 8
COLUMNS = [
    "company",  # 운용회사
    "product_name",  # 상품명
    "product_type",  # 상품유형
    "eligible_tdf",  # 적격 TDF 여부 (O/X)
    "risk_grade",  # 위험등급
    "inception_date",  # 설정일
    "net_assets_million_krw",  # 순자산 총액 (백만원)
    "return_1y_pct",
    "return_3y_pct",
    "return_5y_pct",
    "return_7y_pct",
    "return_10y_pct",
    "total_fee_pct",  # 펀드 총보수·비용(%)
    "providers_raw",  # 상품 취급 퇴직연금사업자 (콤마 구분 원문)
]


# 상품명 키워드 기반 테마 분류. 우선순위 순서대로 첫 매치를 채택하고, 이름에 테마
# 키워드가 전혀 없는 채권/채권혼합형은 상품유형으로 마지막 판단함. 그래도 안 걸리면
# '기타'(대부분 테마 없는 액티브 국내/해외 주식형, 20여 건 수준).
THEME_RULES = [
    ("TDF·생애주기형", r"TDF|TIF|평생소득|OCIO|MySuper|알아서|EMP|멀티에셋|롱숏|타겟리턴|스마트롱숏"),
    ("반도체", r"반도체"),
    ("AI·로봇", r"(?<!반도체)AI|로봇|로보틱스|휴머노이드|드론|UAM|ChatAI|소프트웨어|테크놀로지|메타버스|양자컴퓨팅"),
    ("2차전지·전기차", r"2차전지|전기차|자율주행|자동차"),
    ("방산·우주항공", r"방산|우주항공|조선|K방산"),
    ("원자력·에너지", r"원자력|SMR|신재생에너지|수소|연료전지|전력|천연가스"),
    ("헬스케어·바이오", r"헬스케어|바이오|비만치료제"),
    ("배당·인컴", r"배당|인컴|커버드콜"),
    ("중국", r"차이나|CSI300|항셍|중국"),
    ("신흥국(인도·베트남 등)", r"베트남|인디아|인도|아세안|이머징"),
    ("소비재", r"화장품|럭셔리|컨슈머"),
    ("채권·단기자금", r"국공채|국채|통안채|회사채|MMF|CD금리|단기채|크레딧|국고채"),
    ("금융·그룹주", r"은행|증권주|그룹주|지주회사"),
    ("미국·글로벌지수", r"S&P500|나스닥|다우존스|MSCI|코스닥150|KRX|TotalReturn|선진국|필라델피아|WideMoat|니케이|유로스탁스"),
    ("국내주식(일반)", r"코리아|KOSPI200|TIGER200|KODEX\s?200|가치|업종일등|코스닥액티브|코어테크|이노베이터|서학개미|구글밸류체인|밸류업|켄쇼|파워인덱스|장기성장|밸런스알파|유럽셀렉션|중소형|필승|한국의힘|그룹40|삼성그룹|한화그룹주"),
    ("해외주식(일반)", r"글로벌리치투게더|글로벌솔루션|글로벌다이나믹|글로벌그로스|글로벌이노베이션|글로벌혁신"),
    ("채권혼합(안정추구형)", r"채권혼합|국공채혼합|롱텀밸류|마이스터|줌인밸류|타겟리턴"),
]


def classify_theme(product_name: str, product_type: str) -> str:
    for theme, pattern in THEME_RULES:
        if re.search(pattern, product_name):
            return theme
    if product_type == "채권형":
        return "채권·단기자금"
    if product_type == "채권혼합형":
        return "채권혼합(안정추구형)"
    return "기타"


def _clean_float(value) -> float | None:
    if pd.isna(value):
        return None
    if isinstance(value, str):
        value = value.replace(",", "").strip()
        if not value:
            return None
    return float(value)


def _clean_date(value) -> str | None:
    if pd.isna(value):
        return None
    return str(value).strip().replace(".", "-")


def load_products() -> list[dict]:
    raw = pd.read_excel(INPUT_XLSX, sheet_name="Sheet0", header=None)
    rows = raw.iloc[DATA_START_ROW:].reset_index(drop=True)
    rows.columns = COLUMNS[: len(rows.columns)]

    products = []
    for i, row in rows.iterrows():
        providers = [p.strip() for p in str(row["providers_raw"]).split(",") if p.strip()]
        product = {
            "id": f"ETF-{i + 1:04d}",
            "company": str(row["company"]).strip(),
            "product_name": str(row["product_name"]).strip(),
            "is_etf": "상장지수" in str(row["product_name"]),
            "product_type": str(row["product_type"]).strip(),
            "theme": classify_theme(str(row["product_name"]).strip(), str(row["product_type"]).strip()),
            "eligible_tdf": str(row["eligible_tdf"]).strip() == "O",
            "risk_grade": str(row["risk_grade"]).strip(),
            "inception_date": _clean_date(row["inception_date"]),
            "net_assets_million_krw": _clean_float(row["net_assets_million_krw"]),
            "annual_return_pct": {
                "1y": _clean_float(row["return_1y_pct"]),
                "3y": _clean_float(row["return_3y_pct"]),
                "5y": _clean_float(row["return_5y_pct"]),
                "7y": _clean_float(row["return_7y_pct"]),
                "10y": _clean_float(row["return_10y_pct"]),
            },
            "total_fee_pct": _clean_float(row["total_fee_pct"]),
            "providers": providers,
        }
        products.append(product)

    return products


def save_json(products: list[dict]) -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    out_path = DATA_DIR / "products.json"
    out_path.write_text(json.dumps(products, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_path


def _format_won(million_krw: float | None) -> str:
    if million_krw is None:
        return "정보 없음"
    return f"{million_krw / 100:,.1f}억원"


def _format_pct(value: float | None) -> str:
    return "정보 없음" if value is None else f"{value:.2f}%"


def _slug(text: str) -> str:
    return re.sub(r"[^0-9A-Za-z가-힣]+", "", text)[:30]


PERIOD_LABELS = {"1y": "1년", "3y": "3년", "5y": "5년", "7y": "7년", "10y": "10년"}


def to_markdown(product: dict) -> str:
    returns = product["annual_return_pct"]
    return_lines = "\n".join(
        f"- {PERIOD_LABELS[period]}: {_format_pct(returns[period])}"
        for period in ["1y", "3y", "5y", "7y", "10y"]
        if returns[period] is not None
    ) or "- 공시된 기간별 수익률 없음"

    frontmatter = (
        "---\n"
        f"id: {product['id']}\n"
        f"company: {product['company']}\n"
        f"product_name: {product['product_name']}\n"
        f"is_etf: {str(product['is_etf']).lower()}\n"
        f"product_type: {product['product_type']}\n"
        f"theme: {product['theme']}\n"
        f"risk_grade: {product['risk_grade']}\n"
        f"inception_date: {product['inception_date']}\n"
        "---\n\n"
    )

    body = (
        f"# {product['product_name']}\n\n"
        f"운용회사: {product['company']}\n"
        f"테마: {product['theme']}\n"
        f"상품유형: {product['product_type']}"
        f"{' (ETF)' if product['is_etf'] else ' (일반 펀드)'}\n"
        f"적격 TDF 여부: {'예' if product['eligible_tdf'] else '아니오'}\n"
        f"위험등급: {product['risk_grade']}\n"
        f"설정일: {product['inception_date'] or '정보 없음'}\n"
        f"순자산총액: {_format_won(product['net_assets_million_krw'])}\n\n"
        f"## 연평균 수익률\n{return_lines}\n\n"
        f"## 비용\n펀드 총보수·비용: {_format_pct(product['total_fee_pct'])}\n\n"
        f"## 취급 퇴직연금사업자\n{', '.join(product['providers']) or '정보 없음'}\n"
    )

    return frontmatter + body


def save_markdown_files(products: list[dict]) -> int:
    PRODUCTS_MD_DIR.mkdir(parents=True, exist_ok=True)
    for product in products:
        filename = f"{product['id']}-{_slug(product['product_name'])}.md"
        (PRODUCTS_MD_DIR / filename).write_text(to_markdown(product), encoding="utf-8")
    return len(products)


def run() -> None:
    products = load_products()
    json_path = save_json(products)
    md_count = save_markdown_files(products)
    etf_count = sum(1 for p in products if p["is_etf"])

    print(f"총 {len(products)}개 상품 변환 완료 (그중 ETF {etf_count}개)")
    print(f"JSON: {json_path}")
    print(f"Markdown: {PRODUCTS_MD_DIR} ({md_count}개 파일)")


if __name__ == "__main__":
    run()
