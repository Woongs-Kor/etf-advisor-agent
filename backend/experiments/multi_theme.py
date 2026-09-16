"""단일 테마(첫 매치만 채택)로 분류된 상품을, 매칭되는 정규식 규칙을 전부 모아
다중 테마로 재분류하는 실험용 모듈.

scripts/convert_xlsx.py의 THEME_RULES를 그대로 재사용하되, classify_theme()처럼
"첫 매치만 채택"하지 않고 "매치되는 거 전부 모음"으로 바꿈. 운영 데이터
(products.json, data/products/*.md, 실제 벡터DB gwangju_etf_products)는 여기서
전혀 안 건드리고, 결과는 별도의 실험용 컬렉션에만 반영함
(build_multitheme_collection.py 참고).
"""

import re

from scripts.convert_xlsx import THEME_RULES


def classify_themes_multi(product_name: str, product_type: str) -> list[str]:
    """THEME_RULES 중 매칭되는 패턴을 전부 모아 반환함(순서=THEME_RULES 우선순위 순서)."""
    matched = [theme for theme, pattern in THEME_RULES if re.search(pattern, product_name)]
    if matched:
        return matched
    if product_type == "채권형":
        return ["채권·단기자금"]
    if product_type == "채권혼합형":
        return ["채권혼합(안정추구형)"]
    return ["기타"]
