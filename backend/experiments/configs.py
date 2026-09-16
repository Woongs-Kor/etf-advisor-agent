"""비교해볼 검색 설정들을 정의함.

문서 쪽(chunk_size/chunk_overlap)과 질의 쪽(query_template/top_k)을 독립적으로
바꿔볼 수 있음. 새 설정을 실험하고 싶으면 CONFIGS에 한 줄 추가하면 됨 — run.py가
chunk_size/chunk_overlap이 같은 설정끼리는 임베딩을 한 번만 하고 재사용함.

query_template은 {risk_profile}, {theme} 두 자리를 채워 넣을 수 있음(둘 다 안 써도 됨).
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class RetrievalConfig:
    name: str
    chunk_size: int = 2000
    chunk_overlap: int = 200
    query_template: str = "{risk_profile} {theme} 테마"
    top_k: int = 10


CONFIGS = [
    # 현재 운영 중인 설정과 동일(비교 기준선).
    RetrievalConfig(name="baseline"),
    # 질의에서 위험성향을 빼고 테마 단어만 남기면 어떻게 되는지.
    RetrievalConfig(name="theme_only_query", query_template="{theme}"),
    # 자연스러운 문장형 질의로 바꾸면 어떻게 되는지.
    RetrievalConfig(name="theme_phrase_query", query_template="{theme} 관련 상품 추천해줘"),
    # top_k를 좁히거나(정밀도 위주) 넓히면(재현 위주) 어떻게 되는지.
    RetrievalConfig(name="top_k_5", top_k=5),
    RetrievalConfig(name="top_k_20", top_k=20),
    # 청크 크기 스윕 — 운영 문서는 짧아서(공시 요약 수준) chunk_size=2000(baseline)
    # 이면 대부분 1개 청크로 끝남. 100~1000자로 일부러 더 잘게 잘라가며, 과도한
    # 청킹이 사실을 여러 조각으로 흩어버려 검색 품질을 떨어뜨리는지, 아니면
    # 오히려 더 정확한 매칭을 돕는지 단계별로 확인함(오버랩은 각 크기의 10%).
    RetrievalConfig(name="chunk_100", chunk_size=100, chunk_overlap=10),
    RetrievalConfig(name="chunk_200", chunk_size=200, chunk_overlap=20),
    RetrievalConfig(name="chunk_500", chunk_size=500, chunk_overlap=50),
    RetrievalConfig(name="chunk_1000", chunk_size=1000, chunk_overlap=100),
]
