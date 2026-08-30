"""비교/순위/조회는 전부 결정론적 함수가 계산하고, LLM은 결과를 자연어로 설명만
함 — 소형 로컬 모델에게 비교/정렬 판단(뭐가 더 나은지, 순서가 어떻게 되는지)까지
맡기면 신뢰할 수 없다는 판단에 따른 설계.
"""

from collections import Counter

from src.agent.llm import get_chat_model
from src.catalog.data import find_by_name, get_by_id, load_products
from src.catalog.schemas import (
    CompareResponse,
    LookupResponse,
    ProductDetail,
    RankRequest,
    RankResponse,
    ThemeCount,
    ThemeProduct,
    ThemeProductsResponse,
)
from src.db.vectorstore import get_vectorstore

DISCLAIMER = (
    "본 정보는 참고용이며 투자자문이 아닙니다. 과거 수익률은 미래 수익을 보장하지 않으며, "
    "투자 원금 손실이 발생할 수 있습니다. DC형 위험자산 편입 한도 등 최신 규정은 별도 확인이 필요합니다."
)

# ETF 기준으로 이 개수 이하인 테마는 버튼을 따로 두지 않고 "기타"로 묶음.
THEME_MERGE_THRESHOLD = 2


def _to_detail(p: dict) -> ProductDetail:
    return ProductDetail(
        id=p["id"],
        product_name=p["product_name"],
        company=p["company"],
        is_etf=p["is_etf"],
        product_type=p["product_type"],
        risk_grade=p["risk_grade"],
        total_fee_pct=p["total_fee_pct"],
        annual_return_pct=p["annual_return_pct"],
        net_assets_million_krw=p["net_assets_million_krw"],
    )


def _format_detail_for_prompt(p: ProductDetail) -> str:
    returns = ", ".join(
        f"{k}={v}%" for k, v in p.annual_return_pct.items() if v is not None
    ) or "공시된 수익률 없음"
    return (
        f"[{p.id}] {p.product_name} ({p.company}) / 상품유형: {p.product_type} / "
        f"위험등급: {p.risk_grade} / 보수: {p.total_fee_pct}% / 연평균수익률: {returns}"
    )


def _narrate(instruction: str, details: list[ProductDetail]) -> str:
    facts = "\n".join(_format_detail_for_prompt(d) for d in details)
    prompt = (
        f"{instruction} 아래 숫자만 근거로 3~5문장의 자연스러운 한국어 설명을 작성하라. "
        "여기 없는 정보를 지어내지 마라.\n\n" + facts
    )
    return get_chat_model(temperature=0).invoke(prompt).content


def _minor_theme_names(etfs: list[dict]) -> set[str]:
    """"기타" 버튼 하나로 묶이는 원래 테마 이름들. 이미 "기타"였거나, ETF 개수가
    THEME_MERGE_THRESHOLD 이하라 따로 버튼을 두기엔 너무 적은 테마."""
    counts = Counter(p["theme"] for p in etfs)
    return {theme for theme, n in counts.items() if theme == "기타" or n <= THEME_MERGE_THRESHOLD}


def list_etf_themes() -> list[ThemeCount]:
    """테마 버튼에 쓸 이름과 개수를 반환함. 개수 적은 테마는 "기타" 하나로 합침."""
    etfs = [p for p in load_products() if p["is_etf"]]
    counts = Counter(p["theme"] for p in etfs)
    minor = _minor_theme_names(etfs)

    result = [ThemeCount(theme=t, count=n) for t, n in counts.items() if t not in minor]
    result.sort(key=lambda c: -c.count)

    minor_total = sum(n for t, n in counts.items() if t in minor)
    if minor_total:
        result.append(ThemeCount(theme="기타", count=minor_total))
    return result


def _to_theme_product(p: dict) -> ThemeProduct:
    return ThemeProduct(
        id=p["id"],
        product_name=p["product_name"],
        company=p["company"],
        risk_grade=p["risk_grade"],
        total_fee_pct=p["total_fee_pct"],
        annual_return_pct=p["annual_return_pct"],
        short_term_return_pct=p.get("short_term_return_pct", {}),
        url=p.get("url"),
        theme=p["theme"],
    )


def get_etf_products_by_theme(theme: str) -> ThemeProductsResponse:
    """테마 하나의 ETF 목록을 반환함. "기타"를 넘기면 개수 적어서 묶인 테마들을 다 모아
    반환함 — 원래 theme 값은 그대로 두니, 화면에서 원래 테마별로 다시 나눠 보여줄 수 있음."""
    etfs = [p for p in load_products() if p["is_etf"]]
    if theme == "기타":
        minor = _minor_theme_names(etfs)
        matched = [p for p in etfs if p["theme"] in minor]
    else:
        matched = [p for p in etfs if p["theme"] == theme]
    return ThemeProductsResponse(theme=theme, products=[_to_theme_product(p) for p in matched])


def lookup_product(query: str) -> LookupResponse:
    """상품명(정확하지 않아도 됨)으로 취급 여부를 확인함. 결과에 있으면 광주은행 취급 상품."""
    matches = find_by_name(query)
    return LookupResponse(
        query=query, found=bool(matches), matches=[_to_detail(p) for p in matches]
    )


def compare_products(product_ids: list[str]) -> CompareResponse:
    found = [get_by_id(pid) for pid in product_ids]
    missing = [pid for pid, p in zip(product_ids, found) if p is None]
    if missing:
        raise ValueError(f"존재하지 않는 상품 id: {', '.join(missing)}")

    details = [_to_detail(p) for p in found]
    summary = _narrate("아래 상품들을 비교해서 설명하라.", details)
    return CompareResponse(products=details, summary=summary, disclaimer=DISCLAIMER)


def rank_products(request: RankRequest) -> RankResponse:
    if request.theme_query:
        vectorstore = get_vectorstore()
        hits = vectorstore.similarity_search(request.theme_query, k=50)
        candidate_ids = {doc.metadata.get("id") for doc in hits}
        candidates = [p for p in load_products() if p["id"] in candidate_ids]
    else:
        candidates = load_products()

    if request.min_risk_grade is not None:
        candidates = [p for p in candidates if (p["risk_grade_num"] or 0) >= request.min_risk_grade]
    if request.max_risk_grade is not None:
        candidates = [p for p in candidates if (p["risk_grade_num"] or 99) <= request.max_risk_grade]
    if request.product_type:
        candidates = [p for p in candidates if p["product_type"] == request.product_type]

    def sort_key(p: dict) -> float:
        if request.sort_by == "total_fee_pct":
            value = p["total_fee_pct"]
        elif request.sort_by == "net_assets":
            value = p["net_assets_million_krw"]
        else:
            period = request.sort_by.removeprefix("return_")
            value = p["annual_return_pct"].get(period)
        # 정렬 기준 값이 없는 상품은 항상 맨 뒤로 보낸다 (오름차순/내림차순 무관)
        if value is None:
            return float("inf") if request.ascending else float("-inf")
        return value

    candidates.sort(key=sort_key, reverse=not request.ascending)
    top = candidates[: request.top_n]
    details = [_to_detail(p) for p in top]

    if not details:
        return RankResponse(products=[], summary="조건에 맞는 상품을 찾지 못했습니다.", disclaimer=DISCLAIMER)

    summary = _narrate("아래는 조건에 맞춰 정렬된 상품 목록이다. 순위 순서를 그대로 설명하라.", details)
    return RankResponse(products=details, summary=summary, disclaimer=DISCLAIMER)
