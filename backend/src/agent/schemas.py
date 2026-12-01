from pydantic import BaseModel, Field

from src.news.schemas import NewsItem


class RecommendedEtf(BaseModel):
    """추천 ETF/펀드 상품 1건."""

    product_id: str | None = Field(default=None, description="검색 결과의 상품 id (예: ETF-0001)")
    product_name: str = Field(description="상품명")
    company: str = Field(description="운용회사")
    product_type: str = Field(description="상품유형 (예: 주식형, 채권혼합형)")
    is_etf: bool = Field(default=False, description="ETF 여부. product_id 확정 후 카탈로그 원본으로 채워짐")
    risk_grade: str | None = Field(default=None, description="위험등급 (예: 1등급). 검색 결과에 없으면 null")
    total_fee_pct: str | None = Field(default=None, description="펀드 총보수·비용(%). 검색 결과에 없으면 null")
    annual_return_pct: dict[str, float | None] = Field(
        default_factory=dict,
        description="기간별 연평균 수익률(%). 키: 1y/3y/5y/7y/10y. product_id 확정 후 카탈로그 원본으로 채워짐",
    )
    short_term_return_pct: dict[str, float | None] = Field(
        default_factory=dict,
        description=(
            "크롤링으로 가져온 단기 수익률(%). 키: 1w/1m/3m/6m/1y 중 소스에서 제공하는 것만. "
            "아직 크롤링이 안 된 상품은 빈 dict. product_id 확정 후 카탈로그 원본으로 채워짐"
        ),
    )
    url: str | None = Field(
        default=None, description="상품 상세 정보 페이지 링크. 아직 크롤링이 안 된 상품은 null. product_id 확정 후 카탈로그 원본으로 채워짐"
    )
    reason: str = Field(description="이 사용자의 투자성향·목적에 이 상품을 추천하는 이유")
    investment_period_used: str | None = Field(
        default=None,
        description=(
            "사용자가 요청한 투자 기간으로 정렬할 때 실제로 사용된 기간. 요청한 기간의 데이터가 "
            "없으면(상장·설정한 지 얼마 안 됨) 구할 수 있는 가장 긴 기간으로 대체되며, 이때 "
            "요청 기간과 다를 수 있음. 투자 기간을 지정하지 않았으면 null"
        ),
    )
    investment_period_return_pct: float | None = Field(
        default=None, description="investment_period_used 기준 수익률(%). 대체된 경우 그 기간의 값"
    )


class EtfRecommendationResponse(BaseModel):
    """ETF 추천 에이전트의 최종 구조화 응답."""

    risk_profile: str | None = Field(
        default=None,
        description=(
            "사용자 원본 질문에서 파악한 투자성향 "
            "(안정형/안정추구형/위험중립형/적극투자형/공격투자형 중 하나). 명시되지 않았으면 null"
        ),
    )
    products: list[RecommendedEtf] = Field(
        default_factory=list, description="추천 상품 목록 (없으면 빈 리스트)"
    )
    news: list[NewsItem] = Field(
        default_factory=list,
        description="관심 테마 관련 참고 뉴스 (제목+링크). 추천 상품 선정에는 반영되지 않은 참고 정보",
    )
    follow_up_question: str | None = Field(
        default=None, description="추천을 위해 사용자에게 추가로 물어봐야 할 정보가 있으면 질문"
    )
    disclaimer: str = Field(
        default=(
            "본 답변은 정보 제공을 위한 참고용이며 투자자문이 아닙니다. 과거 수익률은 미래 수익을 "
            "보장하지 않으며, 투자 원금 손실이 발생할 수 있습니다."
        ),
        description="법적 안내 문구",
    )
