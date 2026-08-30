import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
PRODUCTS_MD_DIR = DATA_DIR / "products"
PRODUCTS_JSON = DATA_DIR / "products.json"


@dataclass(frozen=True)
class Settings:
    ollama_base_url: str
    ollama_chat_model: str
    ollama_embedding_model: str
    database_url: str


@dataclass(frozen=True)
class ApiSettings:
    cors_allowed_origins: list[str]


@dataclass(frozen=True)
class NewsSettings:
    naver_client_id: str | None
    naver_client_secret: str | None

    @property
    def configured(self) -> bool:
        return bool(self.naver_client_id and self.naver_client_secret)


def load_settings() -> Settings:
    """임베딩 적재 / Agent 실행에 필요한 설정. 로컬 Ollama 서버와 DB 연결 문자열이 필요함."""
    database_url = os.environ.get("DATABASE_URL")

    if not database_url:
        raise RuntimeError("DATABASE_URL이 .env에 설정되어 있지 않습니다.")

    return Settings(
        ollama_base_url=os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434"),
        ollama_chat_model=os.environ.get(
            "OLLAMA_CHAT_MODEL", "cookieshake/kanana-1.5-2.1b-instruct-2505:Q8_0"
        ),
        ollama_embedding_model=os.environ.get("OLLAMA_EMBEDDING_MODEL", "bge-m3"),
        database_url=database_url,
    )


def load_api_settings() -> ApiSettings:
    """FastAPI 전용 설정. 프론트엔드가 접속할 수 있는 출처(CORS)를 관리함."""
    origins_env = os.environ.get(
        "CORS_ALLOWED_ORIGINS", "http://localhost:5174,http://127.0.0.1:5174"
    )
    return ApiSettings(
        cors_allowed_origins=[origin.strip() for origin in origins_env.split(",") if origin.strip()]
    )


def load_news_settings() -> NewsSettings:
    """네이버 검색(뉴스) API 설정. 키가 없어도 앱은 죽지 않고 뉴스 기능만 비활성화됨."""
    return NewsSettings(
        naver_client_id=os.environ.get("NAVER_CLIENT_ID") or None,
        naver_client_secret=os.environ.get("NAVER_CLIENT_SECRET") or None,
    )
