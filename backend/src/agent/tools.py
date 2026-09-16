from langchain_core.tools import tool

from src.db.vectorstore import get_vectorstore, read_full_content

# 상품 문서가 잘게(100자 단위) 청크로 쪼개져 있어(vectorstore.py 참고), k개를
# 그대로 가져오면 같은 상품의 여러 조각이 자리를 여러 개 차지해 정작 다른 상품이
# 안 보일 수 있음 — 넉넉하게 더 뽑은 뒤 상품 단위로 중복 제거함.
_OVERFETCH_FACTOR = 6


@tool
def search_etf_products(query: str, k: int = 5) -> str:
    """사용자의 투자성향(안정형/위험중립형/공격투자형 등)과 관심 테마·목적에 맞는
    광주은행 DC형 퇴직연금 편입 가능 ETF/펀드 상품을 벡터DB에서 검색한다.
    query에는 투자성향과 관심 테마를 요약한 검색어를 넣는다.
    예: "안정형 배당주 ETF", "공격투자형 반도체 테마"
    """
    vectorstore = get_vectorstore()
    raw_results = vectorstore.similarity_search(query, k=k * _OVERFETCH_FACTOR)

    seen_product_ids: set[str] = set()
    results = []
    for doc in raw_results:
        product_id = doc.metadata.get("parent_id") or doc.metadata.get("id", "-")
        if product_id in seen_product_ids:
            continue
        seen_product_ids.add(product_id)
        results.append(doc)
        if len(results) >= k:
            break

    if not results:
        return "검색된 상품이 없습니다."

    formatted = []
    for doc in results:
        product_id = doc.metadata.get("parent_id") or doc.metadata.get("id", "-")
        title = doc.metadata.get("product_name", "제목 없음")
        company = doc.metadata.get("company", "-")
        risk_grade = doc.metadata.get("risk_grade", "-")
        # 검색은 잘게 쪼갠 조각으로 했지만(정확도용), LLM에게는 그 조각이 속한
        # 상품의 전체 내용(보수·수익률 등)을 보여줌(parent document retrieval).
        source_path = doc.metadata.get("source_path")
        content = read_full_content(source_path) if source_path else doc.page_content
        formatted.append(
            f"### [{product_id}] {title} ({company} / 위험등급 {risk_grade})\n{content[:600]}"
        )

    return "\n\n---\n\n".join(formatted)


TOOLS = [search_etf_products]
