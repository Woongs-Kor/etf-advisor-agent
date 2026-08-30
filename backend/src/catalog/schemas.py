from typing import Literal

from pydantic import BaseModel, Field

SortField = Literal[
    "return_1y", "return_3y", "return_5y", "return_7y", "return_10y", "total_fee_pct", "net_assets"
]


class ProductDetail(BaseModel):
    id: str
    product_name: str
    company: str
    is_etf: bool
    product_type: str
    risk_grade: str
    total_fee_pct: float | None
    annual_return_pct: dict[str, float | None]
    net_assets_million_krw: float | None


class CompareRequest(BaseModel):
    product_ids: list[str] = Field(min_length=2, description="비교할 상품 id 목록 (예: ETF-0001)")


class CompareResponse(BaseModel):
    products: list[ProductDetail]
    summary: str
    disclaimer: str


class RankRequest(BaseModel):
    theme_query: str | None = Field(
        default=None, description="관심 테마 (예: '반도체'). 없으면 전체 상품 대상"
    )
    min_risk_grade: int | None = Field(
        default=None, ge=1, le=6, description="위험등급 하한(숫자, 작을수록 위험). 이 값 이상만"
    )
    max_risk_grade: int | None = Field(
        default=None, ge=1, le=6, description="위험등급 상한(숫자, 클수록 안전). 이 값 이하만"
    )
    product_type: str | None = Field(default=None, description="상품유형 필터 (예: 주식형)")
    sort_by: SortField = "return_1y"
    ascending: bool = Field(default=False, description="오름차순 정렬 여부 (보수 낮은 순 등에 사용)")
    top_n: int = Field(default=5, ge=1, le=20)


class RankResponse(BaseModel):
    products: list[ProductDetail]
    summary: str
    disclaimer: str


class LookupResponse(BaseModel):
    query: str
    found: bool
    matches: list[ProductDetail]


class ThemeCount(BaseModel):
    theme: str
    count: int


class ThemeProduct(BaseModel):
    id: str
    product_name: str
    company: str
    risk_grade: str
    total_fee_pct: float | None
    annual_return_pct: dict[str, float | None]
    short_term_return_pct: dict[str, float | None]
    url: str | None
    theme: str


class ThemeProductsResponse(BaseModel):
    theme: str
    products: list[ThemeProduct]
