"""ETF가 아닌 일반 펀드(327개)의 url·단기 수익률을 운용사별로 크롤링함.

ETF는 네이버페이 증권 하나로 전체가 됐지만(crawl_etf_returns.py), 일반 펀드는 그런
통합 소스가 없음 — 펀드다모아/금융투자협회 오픈API는 둘 다 WebSquare 기반 레거시
시스템이라 간단한 요청으로 뚫기 어렵고, 네이버 금융의 펀드 섹션은 아예 없어짐. 그래서
운용사 자체 홈페이지를 회사별로 따로 뚫는 방식으로 감. 상품 수가 많은 회사부터 순서대로
구현하고, 아직 만들지 않은 회사는 실행 시 건너뛰고 목록으로 알려줌.

한 파일 안에서 회사 하나당 크롤러 클래스 하나로 관리함(OOP, 템플릿 메서드 패턴):
- FundCompanyCrawler(ABC) — 검색어 만들기 → 검색 → 이름 정규화 매칭 → 수익률 수집까지
  이어지는 공통 흐름을 여기서 한 번만 관리함.
- 회사별 서브클래스는 그 회사 사이트에 맞는 search()/build_url()/fetch_returns()만
  구현하면 됨. 이름 표기 관례가 특이한 회사는 normalize()/build_search_query()만
  오버라이드하면 됨(기본 구현은 미래에셋 기준으로 맞춰져 있음).
- CRAWLERS 리스트에 클래스를 추가하면 자동으로 크롤링 대상이 됨.
"""

import difflib
import json
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import requests
import urllib3
from bs4 import BeautifulSoup

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
PRODUCTS_JSON = DATA_DIR / "products.json"

HEADERS = {"User-Agent": "Mozilla/5.0"}
REQUEST_DELAY_SEC = 0.2
SHORT_TERM_PERIODS = ["1w", "1m", "3m", "6m", "1y"]
MATCH_THRESHOLD = 0.85  # 정규화한 이름의 유사도가 이 값 미만이면 매칭하지 않고 비워둠

# 자산운용사 사이트 여러 곳(kim.koreainvestment.com, kiwoomam.com 등)이 중간 인증서
# 체인이 불완전해서 requests 기본 검증으로는 SSL 핸드셰이크가 실패함(브라우저는 더
# 관대하게 처리해서 통과함). 크롤러 전용 세션이라 verify=False로 우회함.
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
SESSION = requests.Session()
SESSION.verify = False


@dataclass
class FundMatch:
    """상품 하나에 대해 회사 사이트에서 찾아낸 결과."""

    product_id: str
    url: str
    returns: dict[str, float | None]


class FundCompanyCrawler(ABC):
    """회사 하나를 담당하는 크롤러의 공통 틀.

    회사마다 사이트 구조가 다르므로 검색/파싱만 서브클래스가 구현하고, 나머지 흐름
    (검색어 생성, 정규화 매칭, 진행 로그, 요청 간 딜레이)은 여기서 한 번만 관리함.
    """

    COMPANY_NAME: str  # products.json의 "company" 값과 정확히 일치해야 함

    @abstractmethod
    def search(self, query: str) -> list[dict]:
        """검색어로 후보 목록을 가져옴. 각 후보 dict는 최소 'name' 키를 가져야 함."""

    @abstractmethod
    def build_url(self, candidate: dict) -> str:
        """매칭된 후보의 상세페이지 url을 만듦."""

    @abstractmethod
    def fetch_returns(self, candidate: dict) -> dict[str, float | None]:
        """매칭된 후보의 기간별 단기 수익률을 가져옴. 키: SHORT_TERM_PERIODS 일부."""

    def normalize(self, name: str) -> str:
        """비교용으로 이름을 다듬음. "종류" 뒤 클래스 표기, 공백, 괄호를 지움.

        표기 관례가 다른 회사(예: 시리즈 번호를 "1" 대신 다른 방식으로 쓰는 경우)는
        오버라이드해서 맞추면 됨.
        """
        name = name.split("종류")[0]
        name = re.sub(r"\s", "", name)
        name = name.replace("호", "")
        name = re.sub(r"[\[\]()]", "", name)
        return name

    def build_search_query(self, product_name: str) -> str:
        """검색용 핵심 이름만 추출함 — 클래스 접미사, 괄호형 유형 표기, 시리즈 번호를 뗌.

        예: "미래에셋퇴직플랜증권자투자신탁 1(주식)종류C-P2e" -> "미래에셋퇴직플랜증권자투자신탁"
        (괄호/대괄호가 여러 겹 붙는 경우가 있어 더 안 줄어들 때까지 반복해서 벗김)
        """
        core = product_name.split("종류")[0].strip()
        while True:
            trimmed = re.sub(r"\s*[\(\[][^()\[\]]*[\)\]]\s*$", "", core).strip()
            if trimmed == core:
                break
            core = trimmed
        return re.sub(r"\s+\d+$", "", core).strip()

    _DIGIT_RUN_RE = re.compile(r"\d{2,}")

    def match(self, product: dict) -> dict | None:
        """상품 하나에 대해 가장 비슷한 후보를 찾음. 확신이 없으면 None(비워둠) —

        비슷한 이름의 다른 상품에 잘못 매칭하는 것보다, 못 찾은 채로 두는 편이 낫다는
        원칙은 ETF 크롤러(crawl_etf_returns.py)와 동일함.

        TDF2050/TDF2060처럼 두 자리 이상 숫자(연도 등) 하나만 다르고 나머지 글자가
        거의 같은 이름들이 실측에서 실제로 나왔다 — difflib 비율만 보면 그 정도
        한 글자 차이는 전체 유사도를 거의 안 깎아서(0.9 후반대) 임계값을 가볍게
        넘어버림. 그래서 정규화한 이름에서 2자리 이상 숫자만 따로 뽑아 후보와
        정확히 같은 집합인지부터 확인하고, 다르면 점수를 보지도 않고 후보에서 뺌.
        """
        query = self.build_search_query(product["product_name"])
        if not query:
            return None

        candidates = self.search(query)
        target = self.normalize(product["product_name"])
        target_digits = set(self._DIGIT_RUN_RE.findall(target))

        best, best_score = None, 0.0
        for candidate in candidates:
            candidate_norm = self.normalize(candidate["name"])
            if set(self._DIGIT_RUN_RE.findall(candidate_norm)) != target_digits:
                continue
            score = difflib.SequenceMatcher(None, candidate_norm, target).ratio()
            if score > best_score:
                best, best_score = candidate, score
        return best if best_score >= MATCH_THRESHOLD else None

    def run(self, products: list[dict]) -> list[FundMatch]:
        """이 회사의 일반 펀드 상품 전체를 매칭 → 수익률 수집까지 처리함."""
        targets = [p for p in products if p["company"] == self.COMPANY_NAME and not p["is_etf"]]
        results = []
        for i, product in enumerate(targets, start=1):
            candidate = self.match(product)
            if candidate is None:
                print(f"  [{self.COMPANY_NAME}] {i}/{len(targets)} 매칭 실패: {product['product_name']}")
                continue

            returns = self.fetch_returns(candidate)
            results.append(FundMatch(product_id=product["id"], url=self.build_url(candidate), returns=returns))
            print(f"  [{self.COMPANY_NAME}] {i}/{len(targets)} 완료: {product['id']}")
            time.sleep(REQUEST_DELAY_SEC)
        return results


class MiraeAssetCrawler(FundCompanyCrawler):
    """미래에셋자산운용(investments.miraeasset.com).

    검색 결과 페이지 자체가 서버 렌더링이고, 결과 카드 안에 상세페이지로 안 가도
    1주/1개월/3개월/6개월/연초/1년/3년/설정이후 수익률이 전부 들어있음.
    """

    COMPANY_NAME = "미래에셋운용"
    SEARCH_URL = "https://investments.miraeasset.com/magi/fund/list.do"
    DETAIL_URL = "https://investments.miraeasset.com/magi/fund/view.do?fundGb={fund_gb}&fundCd={fund_cd}"

    _RATE_NAME_TO_KEY = {"week1": "1w", "month1": "1m", "month3": "3m", "month6": "6m", "year1": "1y"}

    def search(self, query: str) -> list[dict]:
        response = SESSION.get(self.SEARCH_URL, params={"searchText": query}, headers=HEADERS, timeout=15)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")

        candidates = []
        for sector in soup.select("div.sector"):
            checkbox = sector.select_one("input.checked-checkbox")
            if checkbox is None:
                continue
            candidates.append(
                {
                    "name": checkbox.get("data-fund-name", ""),
                    "fund_cd": checkbox.get("data-fund-cd"),
                    "fund_gb": checkbox.get("data-fund-gb"),
                    "sector": sector,
                }
            )
        return candidates

    def build_url(self, candidate: dict) -> str:
        return self.DETAIL_URL.format(fund_gb=candidate["fund_gb"], fund_cd=candidate["fund_cd"])

    def fetch_returns(self, candidate: dict) -> dict[str, float | None]:
        result: dict[str, float | None] = dict.fromkeys(SHORT_TERM_PERIODS)
        for dl in candidate["sector"].select("div.rate dl"):
            key = self._RATE_NAME_TO_KEY.get(dl.get("name"))
            if key is None:
                continue
            dd = dl.select_one("dd")
            text = dd.get_text(strip=True).replace("%", "") if dd else ""
            try:
                result[key] = float(text)
            except ValueError:
                pass
        return result


class SamsungCrawler(FundCompanyCrawler):
    """삼성자산운용(m.samsungfund.com, 모바일 서브도메인이 실제 API 호스트).

    API가 Cloudflare 봇 차단(챌린지) 뒤에 있어서 requests로는 아예 안 뚫림 —
    실제 브라우저(Playwright)로 목록 페이지를 한 번 띄워 챌린지를 통과시킨 뒤,
    그 브라우저 컨텍스트 안에서 fetch로 목록 API를 페이지네이션 호출함(같은
    브라우저 세션 안이라 통과된 챌린지가 이후 요청에도 적용됨).

    이름으로 검색하는 API는 못 찾아서(sFundName 파라미터를 넣어도 결과가 안 나옴),
    페이지네이션으로 전체 목록(300여 개, 페이지당 20개)을 한 번 받아와 로컬에서
    정규화 매칭함. 같은 인스턴스 안에서 캐싱해서 상품마다 다시 받지 않음.

    playwright 패키지가 필요함: `pip install playwright && playwright install chromium`.
    이 프로젝트 다른 크롤러는 requests만으로 동작하므로, import는 이 클래스가 실제로
    쓰일 때만(지연 import) 하도록 함 — playwright가 없어도 다른 회사 크롤링은 문제없이
    돌아가게 하기 위함.

    검증 상태: 이 클래스는 브라우저 자동화 없이는 실제로 돌려볼 수 없는 환경에서
    작성되어, 실행해서 확인하지 못했음. 처음 실행할 때 결과를 꼭 확인할 것.
    """

    COMPANY_NAME = "삼성운용"
    LIST_API = "https://m.samsungfund.com/api/v1/fund/product.do"
    LANDING_URL = "https://www.samsungfund.com/fund/product/list.do"
    DETAIL_URL = "https://www.samsungfund.com/fund/product/view.do?id={fund_cd}"
    _RATE_KEY_TO_PERIOD = {"suikRt1": "1m", "suikRt3": "3m", "suikRt6": "6m", "suikRt12": "1y"}
    _PAGE_DELAY_SEC = 1.5

    def __init__(self) -> None:
        self._catalog: list[dict] | None = None

    def _fetch_all(self) -> list[dict]:
        if self._catalog is not None:
            return self._catalog

        from playwright.sync_api import sync_playwright

        items: list[dict] = []
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(user_agent=HEADERS["User-Agent"])
            page.goto(self.LANDING_URL, wait_until="networkidle", timeout=30000)

            page_no = 1
            while True:
                data = page.evaluate(
                    """
                    async ({ url, pageNo }) => {
                        const body = new URLSearchParams({
                            graphTerm: '3', orderBy: 'DESC', orderByType: 'SUIK_RT3', pageNo: String(pageNo),
                        });
                        const res = await fetch(url, { method: 'POST', body });
                        if (!res.ok) return null;
                        return await res.json();
                    }
                    """,
                    {"url": self.LIST_API, "pageNo": page_no},
                )
                if not data:
                    break
                items.extend(data)
                page_no += 1
                time.sleep(self._PAGE_DELAY_SEC)

            browser.close()

        self._catalog = items
        return items

    def normalize(self, name: str) -> str:
        # "종류" 표기 없이 "[유형]" 괄호 바로 뒤에 클래스가 붙는 방식이라(예:
        # "...증권자투자신탁 1[주식]_Ce"), 첫 대괄호/괄호 앞까지만 비교 대상으로 씀.
        name = re.split(r"[\[\(]", name, maxsplit=1)[0]
        return re.sub(r"\s", "", name)

    def search(self, query: str) -> list[dict]:
        return [{"name": item["fundFnm"], "fund_cd": item["fundCd"], "item": item} for item in self._fetch_all()]

    def build_url(self, candidate: dict) -> str:
        return self.DETAIL_URL.format(fund_cd=candidate["fund_cd"])

    def fetch_returns(self, candidate: dict) -> dict[str, float | None]:
        item = candidate["item"]
        result: dict[str, float | None] = dict.fromkeys(SHORT_TERM_PERIODS)
        for raw_key, period in self._RATE_KEY_TO_PERIOD.items():
            value = item.get(raw_key)
            if value in (None, ""):
                continue
            try:
                result[period] = float(value)
            except ValueError:
                pass
        return result


class KoreaInvestmentTrustCrawler(FundCompanyCrawler):
    """한국투자신탁운용(papi.kitmc.com — kim.koreainvestment.com이 쓰는 내부 API).

    searchValue로 이름 검색이 되고, 응답 하나에 1주/1개월/3개월/6개월/1년 수익률이
    다 들어있음. 단, 검색은 상품(base fund) 하나당 대표 클래스 1건만 돌려줘서, 우리
    상품이 어느 클래스(C-R/C-Re 등)인지까지는 구분을 못 함 — 그래서 클래스 표기는
    비교에서 빼고 base fund 이름으로만 매칭함(클래스가 달라도 같은 펀드의 수익률은
    보수 차이 정도라 정보 제공용으로는 충분히 유효하다고 판단).
    """

    COMPANY_NAME = "한국투자신탁운용"
    SEARCH_API = "https://papi.kitmc.com/api/funds"
    DETAIL_URL = "https://kim.koreainvestment.com/fund/detail?fundCd={fund_cd}"
    _RATE_KEY_TO_PERIOD = {"wk1ErnRt": "1w", "mm1ErnRt": "1m", "mm3ErnRt": "3m", "mm6ErnRt": "6m", "yy1ErnRt": "1y"}

    def normalize(self, name: str) -> str:
        name = re.sub(r"\([^()]*\)\s*$", "", name).strip()  # 마지막 괄호(클래스)는 비교에서 뺌
        name = name.replace("호", "")
        name = re.sub(r"\s", "", name)
        return re.sub(r"[\[\]()]", "", name)

    def search(self, query: str) -> list[dict]:
        response = SESSION.get(
            self.SEARCH_API,
            params={
                "isAllFundPlus": "true",
                "isIgnoreEtf": "false",
                "isOnline": "false",
                "page": 1,
                "riskLevelCode": ["1", "2", "3", "4", "5", "6"],
                "searchValue": query,
                "size": 20,
                "sort": "WK1_ERN_RT_DESC",
            },
            headers=HEADERS,
            timeout=15,
        )
        response.raise_for_status()
        return [{"name": item["fundWhlNm"], "fund_cd": item["fundCd"], "item": item} for item in response.json().get("data", [])]

    def build_url(self, candidate: dict) -> str:
        return self.DETAIL_URL.format(fund_cd=candidate["fund_cd"])

    def fetch_returns(self, candidate: dict) -> dict[str, float | None]:
        item = candidate["item"]
        result: dict[str, float | None] = dict.fromkeys(SHORT_TERM_PERIODS)
        for raw_key, period in self._RATE_KEY_TO_PERIOD.items():
            value = item.get(raw_key)
            if value is not None:
                result[period] = round(float(value), 2)
        return result


class KiwoomCrawler(FundCompanyCrawler):
    """키움투자자산운용(kiwoomam.com — 통합검색 결과 중 펀드 탭이 쓰는 내부 API).

    응답 하나에 1주/1개월/3개월/6개월/1년/3년/5년/설정이후 수익률이 다 들어있어서
    ETF 크롤러보다도 데이터가 풍부함.

    클래스 표기 위치가 상품마다 달라서(유형 괄호 앞에 붙기도, 뒤에 붙기도 함 — 예:
    "...신탁 1C-P2e(퇴직연금)[주식혼합-재간접형]" vs "...신탁 1[주식혼합-재간접형]
    ClassC-P2e(퇴직연금)"), "종류"/괄호 하나로 자르는 다른 회사 방식이 안 통함.
    그 대신 "공백+숫자", "[", "(", "Class" 중 가장 먼저 나오는 지점에서 잘라 핵심
    이름만 뽑음 — 클래스가 어디 붙어있든 그 앞은 대체로 깨끗한 기본 펀드명이라서.
    """

    COMPANY_NAME = "키움투자운용"
    SEARCH_API = "https://www.kiwoomam.com/fund/KI0202010000MSearchAjax"
    DETAIL_URL = "https://www.kiwoomam.com/fund/KI0202020000M?parentfundcode={fund_cd}"
    _RATE_KEY_TO_PERIOD = {
        "suikWk": "1w",
        "suik01": "1m",
        "suik03": "3m",
        "suik06": "6m",
        "suik12": "1y",
    }
    _SPLIT_RE = re.compile(r"\s\d|[\[(]|Class")

    def build_search_query(self, product_name: str) -> str:
        match = self._SPLIT_RE.search(product_name)
        core = product_name[: match.start()] if match else product_name
        return core.strip()

    def normalize(self, name: str) -> str:
        return re.sub(r"\s", "", self.build_search_query(name))

    def search(self, query: str) -> list[dict]:
        response = SESSION.get(
            self.SEARCH_API,
            params={"pageNo": 1, "schContent": query, "schKeyword": "", "gubun": "fund", "schAll": "Y"},
            headers=HEADERS,
            timeout=15,
        )
        response.raise_for_status()
        return [
            {"name": item["fundname"], "fund_cd": item["parentfundcode"], "item": item}
            for item in response.json().get("list", [])
        ]

    def build_url(self, candidate: dict) -> str:
        return self.DETAIL_URL.format(fund_cd=candidate["fund_cd"])

    def fetch_returns(self, candidate: dict) -> dict[str, float | None]:
        item = candidate["item"]
        result: dict[str, float | None] = dict.fromkeys(SHORT_TERM_PERIODS)
        for raw_key, period in self._RATE_KEY_TO_PERIOD.items():
            value = item.get(raw_key)
            if value is not None:
                result[period] = round(float(value), 2)
        return result


class HanwhaCrawler(FundCompanyCrawler):
    """한화자산운용(hanwhafund.co.kr).

    회사 전체 상품이 150개가 안 돼서 검색 없이 한 번에 다 받아와(size=300) 로컬
    매칭함(Samsung과 같은 방식). 이 회사 이름 표기에서 클래스가 "종류" 유무와
    무관하게 "C-RPe(퇴직연금)"류 패턴으로 바로 붙어서, 그 패턴을 정규식으로 직접
    지워 비교함.
    """

    COMPANY_NAME = "한화자산운용"
    LIST_API = "https://www.hanwhafund.co.kr/api/fund"
    DETAIL_URL = "https://www.hanwhafund.co.kr/ko/fund/search/{fund_cd}"
    _RATE_KEY_TO_PERIOD = {"fn1m": "1m", "fn3m": "3m", "fn6m": "6m", "fn12m": "1y"}

    def __init__(self) -> None:
        self._catalog: list[dict] | None = None

    def _fetch_all(self) -> list[dict]:
        if self._catalog is None:
            response = SESSION.get(self.LIST_API, params={"page": 1, "size": 300}, headers=HEADERS, timeout=15)
            response.raise_for_status()
            self._catalog = response.json()["list"]["content"]
        return self._catalog

    def normalize(self, name: str) -> str:
        name = re.sub(r"\(퇴직연금[^)]*\)", "", name)
        name = re.sub(r"종류", "", name)
        name = re.sub(r"C-RPE?e?", "", name, flags=re.IGNORECASE)
        name = re.sub(r"\bRPe?\b", "", name)
        name = re.sub(r"\bO\b", "", name)
        return re.sub(r"\s", "", name)

    def search(self, query: str) -> list[dict]:
        return [{"name": item["name"], "fund_cd": item["fundCd"], "item": item} for item in self._fetch_all()]

    def build_url(self, candidate: dict) -> str:
        return self.DETAIL_URL.format(fund_cd=candidate["fund_cd"])

    def fetch_returns(self, candidate: dict) -> dict[str, float | None]:
        item = candidate["item"]
        result: dict[str, float | None] = dict.fromkeys(SHORT_TERM_PERIODS)
        for raw_key, period in self._RATE_KEY_TO_PERIOD.items():
            value = item.get(raw_key)
            if value is not None:
                result[period] = round(float(value), 2)
        return result


# 상품 수가 많은 순서대로 구현. 아직 없는 회사(KB 등)는 여기에 클래스를 추가하고
# CRAWLERS에 등록하면 됨.
#
# SamsungCrawler는 playwright가 설치되어 있어야 동작함(requirements.txt 참고).
# 이 파일을 작성한 환경에는 playwright를 설치할 수 없어 실행해서 확인하지 못했으니,
# 처음 돌릴 때 결과(매칭 개수, 값)를 꼭 확인할 것.
CRAWLERS: list[type[FundCompanyCrawler]] = [
    MiraeAssetCrawler,
    KoreaInvestmentTrustCrawler,
    KiwoomCrawler,
    HanwhaCrawler,
    SamsungCrawler,
]


def _next_snapshot_path() -> Path:
    existing = list(DATA_DIR.glob("fund_returns_*.xlsx"))
    numbers = [int(m.group(1)) for p in existing if (m := re.search(r"fund_returns_(\d+)\.xlsx$", p.name))]
    return DATA_DIR / f"fund_returns_{max(numbers, default=0) + 1}.xlsx"


def run() -> None:
    products = json.loads(PRODUCTS_JSON.read_text(encoding="utf-8"))
    non_etf_companies = {p["company"] for p in products if not p["is_etf"]}
    implemented = {crawler_cls.COMPANY_NAME for crawler_cls in CRAWLERS}
    not_yet = sorted(non_etf_companies - implemented)
    if not_yet:
        print("아직 크롤러가 없는 회사(건너뜀):", ", ".join(not_yet))

    all_matches: list[FundMatch] = []
    for crawler_cls in CRAWLERS:
        print(f"=== {crawler_cls.COMPANY_NAME} 시작 ===")
        try:
            all_matches.extend(crawler_cls().run(products))
        except Exception as e:
            # 한 회사가 (의존성 누락, 사이트 구조 변경, 네트워크 오류 등으로) 실패해도
            # 나머지 회사 크롤링과 지금까지 모은 결과는 그대로 살림.
            print(f"  [{crawler_cls.COMPANY_NAME}] 실패, 건너뜀: {e}")

    if not all_matches:
        print("매칭된 상품이 없습니다.")
        return

    by_id = {p["id"]: p for p in products}
    for m in all_matches:
        by_id[m.product_id]["url"] = m.url
    PRODUCTS_JSON.write_text(json.dumps(products, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"products.json에 url {len(all_matches)}건 반영")

    rows = [{"product_id": m.product_id, "url": m.url, **m.returns} for m in all_matches]
    snapshot_path = _next_snapshot_path()
    pd.DataFrame(rows).to_excel(snapshot_path, index=False)
    print(f"단기 수익률 스냅샷 저장: {snapshot_path}")


if __name__ == "__main__":
    run()
