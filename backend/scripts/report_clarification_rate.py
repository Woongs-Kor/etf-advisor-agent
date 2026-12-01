"""agent_query_log.jsonl을 읽어 "명확화 요청 비율"(전체 질의 중 request_clarification
도구가 호출된 비율)을 계산함. 이 지표가 높으면 검색/질의 이해가 막연한 질문을 잘
못 다루고 있다는 신호라, 개선 전/후를 비교하는 지표로 쓸 수 있음.

사용법:
    python -m scripts.report_clarification_rate
"""

import json
import math

from src.agent.telemetry import LOG_PATH


def wilson_ci(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    phat = successes / n
    denom = 1 + z**2 / n
    center = phat + z**2 / (2 * n)
    margin = z * math.sqrt(phat * (1 - phat) / n + z**2 / (4 * n**2))
    return ((center - margin) / denom, (center + margin) / denom)


def report() -> None:
    if not LOG_PATH.exists():
        print(f"{LOG_PATH}가 없습니다. 에이전트를 한 번 이상 호출한 뒤 다시 실행하세요.")
        return

    rows = []
    with LOG_PATH.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))

    n = len(rows)
    if n == 0:
        print("로그가 비어 있습니다.")
        return

    clarified = sum(1 for r in rows if r["clarification_requested"])
    rate = clarified / n
    lo, hi = wilson_ci(clarified, n)

    print(f"전체 질의 수: {n}")
    print(f"명확화 요청 수: {clarified}")
    print(f"명확화 요청 비율: {rate:.3f} (95% CI [{lo:.3f}, {hi:.3f}], Wilson)")

    if clarified:
        print("\n최근 명확화 요청 사례:")
        for r in [r for r in rows if r["clarification_requested"]][-5:]:
            print(f"  - 질문: {r['message']!r}")
            print(f"    요청 정보: {r['missing_info']}")


if __name__ == "__main__":
    report()
