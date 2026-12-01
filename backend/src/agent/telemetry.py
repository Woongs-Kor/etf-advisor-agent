"""에이전트 호출 로그.

질의마다 한 줄씩(JSONL) 남겨서, 나중에 "명확화 요청 비율"(request_clarification
tool이 얼마나 자주 호출됐는지) 같은 지표를 계산하고 개선 여부를 통계적으로
검증할 수 있게 함. 로깅 실패가 실제 응답을 막으면 안 되므로 예외는 무시함.
"""

import json
from datetime import datetime, timezone

from src.config import DATA_DIR

LOG_PATH = DATA_DIR / "agent_query_log.jsonl"


def log_query(message: str, clarification_requested: bool, missing_info: str | None = None) -> None:
    try:
        row = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "message": message,
            "clarification_requested": clarification_requested,
            "missing_info": missing_info,
        }
        with LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:
        pass
