"""네이버 검색(뉴스) API 클라이언트.

2026-06-25 "NAVER API HUB" 출시 이후, 기존 developers.naver.com 개발자센터
방식(X-Naver-Client-Id/Secret, openapi.naver.com)은 뉴스 검색을 포함한 일반
검색 API에서 NAVER API HUB로 이관됨(쇼핑/책/전문자료 검색은 2026-07-31부로
완전 종료, 대체 API 없음). 이관 후 절차/방식은 기존과 다름:

- 계정: 일반 네이버 계정이 아니라 **네이버 클라우드 플랫폼(NCP)** 계정이 필요함.
- 발급: NCP 콘솔에서 Application 생성 → 사용할 Search API 선택 → Client ID/Secret
  발급 (developers.naver.com에서 예전에 발급받은 키는 재사용 불가, 새로 발급해야 함).
- 인증 헤더: X-Naver-Client-Id/Secret → `X-NCP-APIGW-API-KEY-ID` / `X-NCP-APIGW-API-KEY`.
- 엔드포인트: openapi.naver.com/v1/search/news.json → naverapihub.apigw.ntruss.com/search/v1/news.

키가 없어도 이 모듈을 쓰는 쪽(news/service.py)이 죽지 않도록, 여기서는 단순히
requests 예외/설정 누락을 그대로 올림 — 호출부에서 감싸 처리함.
"""

import html
import re

import requests

from src.config import load_news_settings

NEWS_SEARCH_URL = "https://naverapihub.apigw.ntruss.com/search/v1/news"

_TAG_RE = re.compile(r"<[^>]+>")


class NewsApiNotConfigured(Exception):
    """NAVER_CLIENT_ID/SECRET이 설정되지 않았을 때 발생시킴."""


def _clean_text(raw: str) -> str:
    return html.unescape(_TAG_RE.sub("", raw)).strip()


def search_news(query: str, display: int = 5) -> list[dict]:
    """query로 뉴스를 검색해 [{title, url, pub_date}, ...] 형태로 반환함.

    타이틀/설명에 포함된 <b> 강조 태그와 HTML 엔티티는 정리해서 반환함.
    원문 링크(originallink)가 있으면 그걸 쓰고, 없으면 네이버 뉴스 링크(link)를 씀.
    """
    settings = load_news_settings()
    if not settings.configured:
        raise NewsApiNotConfigured("NAVER_CLIENT_ID/NAVER_CLIENT_SECRET이 설정되지 않았습니다.")

    headers = {
        "X-NCP-APIGW-API-KEY-ID": settings.naver_client_id,
        "X-NCP-APIGW-API-KEY": settings.naver_client_secret,
    }
    params = {"query": query, "display": display, "sort": "date"}

    response = requests.get(NEWS_SEARCH_URL, headers=headers, params=params, timeout=10)
    response.raise_for_status()
    items = response.json().get("items", [])

    return [
        {
            "title": _clean_text(item.get("title", "")),
            "url": item.get("originallink") or item.get("link", ""),
            "pub_date": item.get("pubDate"),
        }
        for item in items
    ]
