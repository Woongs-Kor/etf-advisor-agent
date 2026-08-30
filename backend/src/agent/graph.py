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

import re

from langchain.agents import create_agent
from langchain_core.messages import ToolMessage
from pydantic import BaseModel, Field

from src.agent.llm import get_chat_model
from src.agent.prompts import SYSTEM_PROMPT
from src.agent.schemas import EtfRecommendationResponse
from src.agent.tools import TOOLS
from src.catalog.data import get_by_id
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


def _resolve_product_id(product_name: str, name_to_id: dict[str, str]) -> str | None:
    """추출된 product_name으로 검색 결과의 id를 찾음.

    질문에 "ETF"라는 단어가 없으면 모델이 최종 답변을 "삼성운용 - 삼성KODEX..."처럼
    운용사명을 앞에 붙인 문장으로 쓰는 경우가 실측으로 확인되어, 정확히 일치하는
    이름이 없으면 검색 결과 상품명이 뒤쪽에 그대로 붙어 있는지(접미사로 포함되는지)
    한 번 더 확인함. 운용사명을 무작정 앞에서 잘라내는 방식은 안 씀 — 실제 상품명
    안에 있는 클래스 코드("C-RPe" 등)에도 대시가 섞여 있어 잘못 잘릴 위험이 있음.
    """
    if product_name in name_to_id:
        return name_to_id[product_name]
    for name, pid in name_to_id.items():
        if len(name) >= 10 and product_name.endswith(name):
            return pid
    return None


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


_FALLBACK_FOLLOW_UP = (
    "질문이 너무 포괄적이면 답변 생성이 불안정할 수 있습니다. 투자성향(안정형/안정추구형/"
    "위험중립형/적극투자형/공격투자형 중 하나), 관심 테마·투자 목적을 조금 더 "
    "구체적으로 말씀해 주세요."
)


def ask(agent, message: str) -> EtfRecommendationResponse:
    """에이전트로 답변을 생성한 뒤, 별도 호출들로 구조화된 추천 결과를 추출함.

    질문이 모호하면(예: "ETF 추천해줘") 소형 모델이 답변을 반복 생성하며 폭주해,
    뒤이은 구조화 추출이 거대한 텍스트를 처리하다 실패하는 경우가 실측으로
    확인됨. num_predict로 1차 방어하고, 그래도 파싱이 실패하면 예외로 죽는
    대신 정보를 더 구체적으로 요청하는 안전한 응답으로 대체함.
    """
    result = agent.invoke({"messages": [{"role": "user", "content": message}]})
    messages = result["messages"]

    answer_text = messages[-1].content
    tool_results = "\n\n".join(m.content for m in messages if isinstance(m, ToolMessage))

    try:
        extractor = get_chat_model(temperature=0).with_structured_output(EtfRecommendationResponse)
        response = extractor.invoke(PRODUCTS_EXTRACTION_PROMPT.format(answer=answer_text))
    except Exception:
        return EtfRecommendationResponse(products=[], follow_up_question=_FALLBACK_FOLLOW_UP)

    try:
        risk_extractor = get_chat_model(temperature=0).with_structured_output(_RiskProfile)
        risk_result = risk_extractor.invoke(RISK_PROFILE_PROMPT.format(message=message))
        response.risk_profile = risk_result.risk_profile
    except Exception:
        pass  # risk_profile은 부가 정보라, 실패해도 전체 응답을 막지 않음.

    _enrich_products_from_catalog(response, _build_name_to_id_map(tool_results))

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
