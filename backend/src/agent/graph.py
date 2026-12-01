"""LangChain 1.0 create_agent 기반 ETF 추천 에이전트.

2단계 구조를 씀: 소형 온프레미스 모델은
"검색 도구 호출 → 구조화 응답 도구 호출"까지 한 번에 이어가지 못해, (1) 에이전트가
도구를 써서 자유 텍스트로 답하게 하고, (2) 그 텍스트를 별도의 구조화 추출 호출로
정리하는 2단계로 나눔.

추출 단계는 실측 결과 세 가지를 더 쪼갬:
1. risk_profile(단순 스칼라)과 products(복잡한 리스트)를 한 번에 추출시키면, 모델이
   리스트 쪽에 신경 쓰느라 risk_profile을 조용히 비워버리는 경우가 잦았음(단독으로
   시키면 정확히 나옴). 그래서 risk_profile은 별도의 단순한 호출로 분리함.
2. product_id는 LLM에게 "정확히 베껴 적기"를 시키지 않음. 검색 결과 원문에서
   정규식으로 상품명→id 매핑을 만들고, LLM이 뽑은 product_name을(모델이 가끔
   "[id] 상품명 (운용사/위험등급)" 헤더 전체를 그대로 베끼는 경우가 있어 정리한 뒤)
   그 매핑에서 찾아 파이썬에서 채움. 정확히 일치하지 않으면 id를 비워둠 —
   비슷한 이름의 다른 상품에 잘못된 id를 붙이는 것보다 나음.
3. company/product_type/risk_grade/total_fee_pct도 LLM이 답변 텍스트에서 옮겨 적게
   두지 않음. 실측해보니 총보수를 "0.5%~1.0%(운용사별 차이 있음)"처럼 실제 값
   (0.463%)과 다르게 뭉뚱그려 지어내는 사례가 나왔음. product_id가 확정되면 이
   필드들은 products.json(정답 데이터)에서 덮어써서, LLM은 "어떤 상품을 왜
   추천하는지"(reason)만 책임지게 함.
"""

import difflib
import re

from langchain.agents import create_agent
from langchain_core.messages import ToolMessage
from pydantic import BaseModel, Field

from src.agent.llm import get_chat_model
from src.agent.prompts import SYSTEM_PROMPT
from src.agent.schemas import EtfRecommendationResponse
from src.agent.telemetry import log_query
from src.agent.tools import TOOLS
from src.catalog.data import RISK_PROFILE_GRADE_RANGES, get_by_id, resolve_period_return, risk_grade_num
from src.news.service import search_news_safe

PRODUCTS_EXTRACTION_PROMPT = (
    "아래는 ETF/펀드 추천 답변이다. 언급된 상품들을 구조화된 형식으로 정리하라. "
    "언급되지 않은 값은 비워두고, 없는 정보를 지어내지 마라.\n\n{answer}"
)

RISK_PROFILE_PROMPT = (
    "다음 문장에서 사용자의 투자성향을 찾아라. 반드시 다음 5개 중 하나여야 한다: "
    "안정형, 안정추구형, 위험중립형, 적극투자형, 공격투자형. "
    "명시적으로 언급되지 않았으면 null로 남겨라.\n\n{message}"
)

THEME_KEYWORD_PROMPT = (
    "다음 문장에서 사용자가 관심 있어 하는 투자 테마·업종을 한두 단어의 검색어로 "
    "뽑아라 (예: '반도체', '배당주', 'AI'). 명시적으로 언급되지 않았으면 null로 남겨라.\n\n{message}"
)


class _RiskProfile(BaseModel):
    risk_profile: str | None = Field(default=None, description="사용자가 밝힌 투자성향")


class _ThemeKeyword(BaseModel):
    keyword: str | None = Field(default=None, description="사용자가 언급한 투자 테마 검색어")


# 검색 결과의 "### [ETF-0001] 상품명 (운용사 / 위험등급 N등급)" 헤더에서 id/상품명을 뽑음.
# 상품명 자체에 괄호가 들어간 경우가 많아(예: "...증권자투자신탁(주식)(H)종류C-P2"),
# 첫 "(" 기준으로 자르면 안 되고 "위험등급"이 포함된 줄 끝의 괄호를 기준으로 잘라야 함.
_TOOL_RESULT_HEADER_RE = re.compile(
    r"###\s*\[([\w-]+)\]\s*(.+?)\s*\([^()]*/\s*위험등급[^()]*\)\s*$", re.MULTILINE
)
# 모델이 product_name에 "[id] 이름 (운용사 / 위험등급 ...)" 전체를 그대로 베낀 경우 정리.
# "(주식)", "(주식-재간접형)"처럼 괄호가 실제 상품명의 일부인 경우가 카탈로그의 절반 가까이라,
# 임의의 트레일링 괄호를 다 지우면 안 되고 헤더 패턴과 똑같이 "위험등급"이 들어간 괄호만 지움.
_LEADING_ID_RE = re.compile(r"^\[[\w-]+\]\s*")
_TRAILING_META_RE = re.compile(r"\s*\([^()]*/\s*위험등급[^()]*\)\s*$")


def build_agent():
    """system_prompt/도구가 바인딩된 에이전트(검색+추론 단계)를 생성함."""
    model = get_chat_model()
    return create_agent(model=model, tools=TOOLS, system_prompt=SYSTEM_PROMPT)


def _clean_product_name(raw_name: str) -> str:
    name = _LEADING_ID_RE.sub("", raw_name)
    name = _TRAILING_META_RE.sub("", name)
    return name.strip()


def _build_name_to_id_map(tool_results: str) -> dict[str, str]:
    return {name.strip(): pid for pid, name in _TOOL_RESULT_HEADER_RE.findall(tool_results)}


_BRACKET_NORMALIZE_RE = re.compile(r"[\[\]]")
_WHITESPACE_RE = re.compile(r"\s")
_DIGIT_RUN_RE = re.compile(r"\d{2,}")
_FUZZY_MATCH_THRESHOLD = 0.8


def _normalize_for_match(name: str) -> str:
    # 모델이 대괄호/소괄호를 섞어 쓰는 경우가 있어([주식] vs (주식)) 비교할 때만 통일함.
    name = _BRACKET_NORMALIZE_RE.sub(lambda m: "(" if m.group() == "[" else ")", name)
    return _WHITESPACE_RE.sub("", name)


def _resolve_product_id(product_name: str, name_to_id: dict[str, str]) -> str | None:
    """추출된 product_name으로 검색 결과의 id를 찾음.

    소형 모델이 최종 답변을 쓸 때 실제 상품명을 조금씩 다르게 옮겨 적는 경우가
    실측으로 여럿 확인됨 — 운용사명을 앞에 붙이거나("삼성운용 - 삼성KODEX..."),
    클래스 코드(종류C-P2e 등)를 빼먹거나, 괄호를 대괄호로 바꿔 쓰는 식. 세 단계로
    매칭을 시도함:
    1) 정확히 일치
    2) 공백 제거 + 괄호 종류 통일 후 한쪽이 다른 쪽에 포함되는지(포함 관계, 최소
       10자 이상만 인정 — 너무 짧은 조각이 우연히 겹치는 걸 방지)
    3) 그래도 안 되면 difflib 유사도 — 단, TDF2050/2060처럼 숫자(연도 등) 하나만
       다른 상품을 잘못 묶는 걸 막기 위해 두 자리 이상 숫자가 정확히 같은 후보만
       봄(crawl_fund_returns.py의 FundCompanyCrawler.match()와 동일한 안전장치).
    비슷한 이름의 다른 상품에 잘못된 id를 붙이는 것보다, 못 찾은 채로 두는 편이 낫음.
    """
    if product_name in name_to_id:
        return name_to_id[product_name]

    target = _normalize_for_match(product_name)
    target_digits = set(_DIGIT_RUN_RE.findall(target))

    best_id, best_score = None, 0.0
    for name, pid in name_to_id.items():
        candidate = _normalize_for_match(name)
        if len(candidate) < 10:
            continue
        if candidate in target or target in candidate:
            return pid  # 포함 관계는 충분히 신뢰할 수 있어 바로 확정

        if set(_DIGIT_RUN_RE.findall(candidate)) != target_digits:
            continue
        score = difflib.SequenceMatcher(None, candidate, target).ratio()
        if score > best_score:
            best_id, best_score = pid, score

    return best_id if best_score >= _FUZZY_MATCH_THRESHOLD else None


def _enrich_products_from_catalog(response: EtfRecommendationResponse, name_to_id: dict[str, str]) -> None:
    for product in response.products:
        product.product_name = _clean_product_name(product.product_name)
        if not product.product_id:
            product.product_id = _resolve_product_id(product.product_name, name_to_id)

        catalog_entry = get_by_id(product.product_id) if product.product_id else None
        if catalog_entry is None:
            continue

        # 사실 필드는 LLM이 옮겨 적은 값을 버리고 카탈로그 원본으로 덮어씀.
        product.product_name = catalog_entry["product_name"]
        product.company = catalog_entry["company"]
        product.product_type = catalog_entry["product_type"]
        product.is_etf = catalog_entry["is_etf"]
        product.risk_grade = catalog_entry["risk_grade"]
        fee = catalog_entry["total_fee_pct"]
        product.total_fee_pct = f"{fee:.3f}%" if fee is not None else None
        product.annual_return_pct = catalog_entry["annual_return_pct"]
        product.short_term_return_pct = catalog_entry.get("short_term_return_pct", {})
        product.url = catalog_entry.get("url")


def _apply_profile_filter_and_sort(
    products: list, risk_profile: str | None, investment_period: str | None
) -> list:
    """위험성향에 맞는 위험등급만 남기고, 요청한 투자 기간의 수익률 순으로 정렬함.

    둘 다 결정론적으로 처리함 — 벡터 검색(의미 매칭)은 "테마에 맞는가"만 책임지고,
    "위험성향에 맞는가"·"원하는 기간에 수익이 좋은가"는 LLM/임베딩의 판단에 맡기지
    않음(둘 다 신뢰할 수 없다고 이미 실측으로 확인됨).
    """
    if risk_profile in RISK_PROFILE_GRADE_RANGES:
        lo, hi = RISK_PROFILE_GRADE_RANGES[risk_profile]
        matched = [p for p in products if (g := risk_grade_num(p.risk_grade)) is not None and lo <= g <= hi]
        # 맞는 게 하나도 없으면 필터링을 포기하고 원래 후보를 그대로 씀 —
        # 빈 결과보다는 위험등급이 안 맞더라도 뭔가 보여주는 게 나음.
        if matched:
            products = matched

    if not investment_period:
        return products

    def _sort_key(p) -> float:
        value, used_period = resolve_period_return(p.annual_return_pct, p.short_term_return_pct, investment_period)
        p.investment_period_used = used_period
        p.investment_period_return_pct = value
        return value if value is not None else float("-inf")

    return sorted(products, key=_sort_key, reverse=True)


_FALLBACK_FOLLOW_UP = (
    "질문이 너무 포괄적이면 답변 생성이 불안정할 수 있습니다. 투자성향(안정형/안정추구형/"
    "위험중립형/적극투자형/공격투자형 중 하나), 관심 테마·투자 목적을 조금 더 "
    "구체적으로 말씀해 주세요."
)


def _find_clarification_request(messages: list) -> str | None:
    """이번 대화에서 에이전트가 request_clarification 도구를 호출했는지 확인하고,
    호출했다면 그때 넘긴 missing_info를 그대로 반환함(로깅 및 follow_up_question용)."""
    for m in messages:
        for call in getattr(m, "tool_calls", None) or []:
            if call.get("name") == "request_clarification":
                return call.get("args", {}).get("missing_info")
    return None


def ask(
    agent,
    message: str,
    risk_profile_hint: str | None = None,
    investment_period: str | None = None,
) -> EtfRecommendationResponse:
    """에이전트로 답변을 생성한 뒤, 별도 호출들로 구조화된 추천 결과를 추출함.

    질문이 모호하면(예: "ETF 추천해줘") 소형 모델이 답변을 반복 생성하며 폭주해,
    뒤이은 구조화 추출이 거대한 텍스트를 처리하다 실패하는 경우가 실측으로
    확인됨. num_predict로 1차 방어하고, 그래도 파싱이 실패하면 예외로 죽는
    대신 정보를 더 구체적으로 요청하는 안전한 응답으로 대체함.

    risk_profile_hint/investment_period는 프론트엔드 폼에서 이미 구조화된 값으로
    받은 것 — message 자유 텍스트에서 LLM이 다시 추출하게 시키지 않고 그대로 씀
    (위험등급 필터링·기간별 정렬에 씀. 벡터 검색/설명 생성 자체는 그대로 message로 함).
    """
    result = agent.invoke({"messages": [{"role": "user", "content": message}]})
    messages = result["messages"]

    answer_text = messages[-1].content
    tool_results = "\n\n".join(m.content for m in messages if isinstance(m, ToolMessage))

    # request_clarification 호출 여부를 여기서 먼저 확인함 — 이후 추출이 실패하든
    # 말든 항상 로그를 남겨야 "명확화 요청 비율"을 정확히 집계할 수 있음.
    missing_info = _find_clarification_request(messages)
    log_query(message, clarification_requested=missing_info is not None, missing_info=missing_info)

    try:
        extractor = get_chat_model(temperature=0).with_structured_output(EtfRecommendationResponse)
        response = extractor.invoke(PRODUCTS_EXTRACTION_PROMPT.format(answer=answer_text))
    except Exception:
        follow_up = f"{missing_info}을(를) 조금 더 구체적으로 말씀해 주세요." if missing_info else _FALLBACK_FOLLOW_UP
        return EtfRecommendationResponse(products=[], follow_up_question=follow_up)

    if risk_profile_hint:
        response.risk_profile = risk_profile_hint  # 프론트엔드가 이미 알려준 값이 LLM 추출보다 확실함.
    else:
        try:
            risk_extractor = get_chat_model(temperature=0).with_structured_output(_RiskProfile)
            risk_result = risk_extractor.invoke(RISK_PROFILE_PROMPT.format(message=message))
            response.risk_profile = risk_result.risk_profile
        except Exception:
            pass  # risk_profile은 부가 정보라, 실패해도 전체 응답을 막지 않음.

    _enrich_products_from_catalog(response, _build_name_to_id_map(tool_results))
    response.products = _apply_profile_filter_and_sort(response.products, response.risk_profile, investment_period)

    # request_clarification이 호출됐으면, 추출된 자유 텍스트보다 이 신호를 우선함
    # (도구 호출은 인자가 그대로 남아 확실하지만, 자유 텍스트 추출은 놓칠 수 있음).
    if missing_info:
        response.products = []
        response.follow_up_question = f"{missing_info}을(를) 조금 더 구체적으로 말씀해 주세요."

    # 뉴스는 추천 판단에 반영되지 않는 참고 정보라, 실패해도 전체 응답을 막지 않음
    # (search_news_safe 자체도 API 키 미설정/호출 실패 시 빈 리스트를 반환하도록 방어되어 있음).
    try:
        theme_extractor = get_chat_model(temperature=0).with_structured_output(_ThemeKeyword)
        theme_result = theme_extractor.invoke(THEME_KEYWORD_PROMPT.format(message=message))
        if theme_result.keyword:
            response.news = search_news_safe(theme_result.keyword)
    except Exception:
        pass

    return response
