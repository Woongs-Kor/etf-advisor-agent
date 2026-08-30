from langchain_ollama import ChatOllama, OllamaEmbeddings

from src.config import load_settings


def get_chat_model(temperature: float = 0, num_predict: int = 1200) -> ChatOllama:
    """추천 답변 생성을 위한 로컬 Ollama 채팅 모델을 반환함.

    temperature=0이 기본값. temperature를 0보다 높게 두면 같은 입력에도 답변
    구체성이 매번 달라져(상품명을 명확히 안 짚기도 함) 구조화 추출이 빈 배열을
    반환하는 경우가 실측으로 확인되어, 처음부터 0으로 고정함.

    num_predict(최대 생성 토큰 수)도 상한을 둠. 정보가 부족한 모호한 질문("ETF
    추천해줘")을 던졌더니 모델이 상품 수백 개를 반복 생성하며 폭주해, 뒤이은 구조화
    추출이 거대한 텍스트를 처리하다 실패하는 경우가 실측으로 확인됨.
    """
    settings = load_settings()
    return ChatOllama(
        model=settings.ollama_chat_model,
        base_url=settings.ollama_base_url,
        temperature=temperature,
        num_predict=num_predict,
    )


def get_embeddings() -> OllamaEmbeddings:
    """상품 문서/질의 임베딩을 위한 로컬 Ollama 임베딩 모델을 반환함."""
    settings = load_settings()
    return OllamaEmbeddings(
        model=settings.ollama_embedding_model,
        base_url=settings.ollama_base_url,
    )
