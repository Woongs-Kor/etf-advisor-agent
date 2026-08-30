from langchain_core.tools import tool

from src.db.vectorstore import get_vectorstore


@tool
def search_etf_products(query: str, k: int = 5) -> str:
    """사용자의 투자성향(안정형/위험중립형/공격투자형 등)과 관심 테마·목적에 맞는
    광주은행 DC형 퇴직연금 편입 가능 ETF/펀드 상품을 벡터DB에서 검색한다.
    query에는 투자성향과 관심 테마를 요약한 검색어를 넣는다.
    예: "안정형 배당주 ETF", "공격투자형 반도체 테마"
    """
    vectorstore = get_vectorstore()
    results = vectorstore.similarity_search(query, k=k)

    if not results:
        return "검색된 상품이 없습니다."

    formatted = []
    for doc in results:
        product_id = doc.metadata.get("id", "-")
        title = doc.metadata.get("product_name", "제목 없음")
        company = doc.metadata.get("company", "-")
        risk_grade = doc.metadata.get("risk_grade", "-")
        formatted.append(
            f"### [{product_id}] {title} ({company} / 위험등급 {risk_grade})\n{doc.page_content[:600]}"
        )

    return "\n\n---\n\n".join(formatted)


TOOLS = [search_etf_products]
