"""뉴스 검색을 추천 흐름에 안전하게 붙이기 위한 래퍼.

뉴스는 어디까지나 참고 정보이지 추천 판단의 근거가 아님 — API 키가 없거나
호출이 실패해도 전체 추천 응답이 죽지 않고, 그냥 뉴스 없이 진행되도록 함.
"""

from src.news.client import search_news
from src.news.schemas import NewsItem


def search_news_safe(query: str, display: int = 5) -> list[NewsItem]:
    if not query:
        return []
    try:
        items = search_news(query, display=display)
    except Exception:
        return []
    return [NewsItem(**item) for item in items]
