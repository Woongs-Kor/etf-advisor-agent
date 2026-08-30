"""구성종목 조회를 API 흐름에 안전하게 붙이기 위한 래퍼.

url이 없는 상품(일반 펀드, url 미확보 ETF)이나 크롤링 실패 시 500 에러로 죽는
대신 빈 목록을 반환함 — 프론트엔드는 "구성종목 정보가 없습니다"로 처리함.
"""

from src.catalog.data import get_by_id
from src.holdings.client import fetch_holdings
from src.holdings.schemas import Holding, HoldingsResponse


def get_holdings_safe(product_id: str) -> HoldingsResponse:
    product = get_by_id(product_id)
    url = product.get("url") if product else None
    if not url:
        return HoldingsResponse(product_id=product_id, holdings=[])

    try:
        raw = fetch_holdings(url)
    except Exception:
        return HoldingsResponse(product_id=product_id, holdings=[])

    return HoldingsResponse(product_id=product_id, holdings=[Holding(**h) for h in raw])
