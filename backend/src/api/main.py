"""광주은행 DC형 퇴직연금 ETF/펀드 추천 Agent를 감싼 FastAPI 백엔드.

지점 직원이 고객 문의(예: "반도체 ETF 사도 되나요")에 답할 때 참고하는 내부 정보
제공 도구. frontend/의 React 앱이 이 API를 호출함.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from src.agent.graph import ask, build_agent
from src.agent.schemas import EtfRecommendationResponse
from src.catalog.schemas import (
    CompareRequest,
    CompareResponse,
    LookupResponse,
    RankRequest,
    RankResponse,
    ThemeCount,
    ThemeProductsResponse,
)
from src.catalog.service import compare_products, get_etf_products_by_theme, list_etf_themes, lookup_product, rank_products
from src.config import load_api_settings
from src.holdings.schemas import HoldingsResponse
from src.holdings.service import get_holdings_safe
from src.news.schemas import NewsItem
from src.news.service import search_news_safe

_state: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    _state["agent"] = build_agent()
    yield
    _state.clear()


app = FastAPI(title="광주은행 DC형 퇴직연금 ETF 추천 API", lifespan=lifespan)

_api_settings = load_api_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_api_settings.cors_allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


class RecommendRequest(BaseModel):
    message: str = Field(
        description=(
            "투자성향(안정형/안정추구형/위험중립형/적극투자형/공격투자형 중 하나), "
            "관심 테마·목적을 "
            "포함해 자연어로 설명한 텍스트"
        ),
        examples=["공격투자형이고 반도체 테마 ETF에 투자하고 싶어요"],
    )
    risk_profile: str | None = Field(
        default=None,
        description="폼에서 선택한 투자성향(구조화 값). message 자유 텍스트보다 이 값을 우선 사용함",
    )
    investment_period: str | None = Field(
        default=None,
        description=(
            "폼에서 선택한 투자 기간. 키: 1w/1m/3m/6m/1y/3y/5y/7y/10y. "
            "지정하면 이 기간 수익률 순으로 정렬함(상장 기간이 짧아 데이터가 없으면 "
            "구할 수 있는 가장 긴 기간으로 대체)"
        ),
    )


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/recommend", response_model=EtfRecommendationResponse)
def recommend(request: RecommendRequest) -> EtfRecommendationResponse:
    """투자성향/관심 테마를 입력받아 구조화된 ETF/펀드 추천 결과를 반환함."""
    agent = _state["agent"]
    return ask(
        agent,
        request.message,
        risk_profile_hint=request.risk_profile,
        investment_period=request.investment_period,
    )


@app.get("/lookup", response_model=LookupResponse)
def lookup(query: str) -> LookupResponse:
    """상품명(정확하지 않아도 됨)으로 광주은행 취급 여부를 확인함."""
    return lookup_product(query)


@app.post("/compare", response_model=CompareResponse)
def compare(request: CompareRequest) -> CompareResponse:
    """상품 id 2개 이상을 받아 수익률/보수/위험등급을 비교함."""
    try:
        return compare_products(request.product_ids)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e


@app.post("/rank", response_model=RankResponse)
def rank(request: RankRequest) -> RankResponse:
    """테마/위험등급/상품유형으로 후보를 좁히고, 지정한 기준으로 정렬한 상위 N개를 반환함."""
    return rank_products(request)


@app.get("/news", response_model=list[NewsItem])
def news(query: str, display: int = 5) -> list[NewsItem]:
    """네이버 검색(뉴스) API로 참고 뉴스를 조회함. API 키 미설정/실패 시 빈 리스트."""
    return search_news_safe(query, display=display)


@app.get("/holdings", response_model=HoldingsResponse)
def holdings(product_id: str) -> HoldingsResponse:
    """ETF 구성종목(상위 10개, 비중 포함)을 조회함. 매일 바뀌는 값이라 스냅샷 없이
    클릭할 때 그때그때 받아옴. url이 없거나(일반 펀드 등) 조회 실패 시 빈 목록."""
    return get_holdings_safe(product_id)


@app.get("/themes", response_model=list[ThemeCount])
def themes() -> list[ThemeCount]:
    """ETF를 테마별로 묶어 버튼에 쓸 이름과 개수를 반환함. 개수 적은 테마는 "기타"로 합침."""
    return list_etf_themes()


@app.get("/themes/{theme}/products", response_model=ThemeProductsResponse)
def theme_products(theme: str) -> ThemeProductsResponse:
    """테마 하나의 ETF 목록을 반환함. "기타"를 넘기면 개수 적어서 묶인 테마들을 다 모아 반환함."""
    return get_etf_products_by_theme(theme)
