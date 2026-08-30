"""ETF 추천 Agent 대화형 CLI."""

from src.agent.graph import ask, build_agent
from src.agent.schemas import EtfRecommendationResponse


def print_response(response: EtfRecommendationResponse) -> None:
    if response.risk_profile:
        print(f"\n(파악된 투자성향: {response.risk_profile})")

    if not response.products:
        print(f"\nAgent: {response.follow_up_question or '조건에 맞는 상품을 찾지 못했습니다.'}")
        return

    print("\nAgent 추천 상품:")
    for i, p in enumerate(response.products, start=1):
        print(f"\n{i}. [{p.product_id or '-'}] {p.product_name} ({p.company} / {p.product_type})")
        print(f"   위험등급: {p.risk_grade or '-'}")
        print(f"   총보수: {p.total_fee_pct or '-'}")
        print(f"   추천 이유: {p.reason}")
    print(f"\n{response.disclaimer}")


def main() -> None:
    agent = build_agent()
    print("광주은행 DC형 퇴직연금 ETF 추천 Agent (종료: exit)")
    print(
        "\n다음 두 가지를 포함해서 입력해주세요:\n"
        "  1) 투자성향 — 안정형 / 안정추구형 / 위험중립형 / 적극투자형 / 공격투자형 중 선택\n"
        "  2) 관심 테마나 투자 목적 (예: 배당, 반도체, 안정적인 채권형 등)\n"
        "예시: \"공격투자형이고 반도체 테마 ETF에 투자하고 싶어요\""
    )

    while True:
        user_input = input("\n사용자: ").strip()
        if user_input.lower() in {"exit", "quit"}:
            break
        if not user_input:
            continue

        response = ask(agent, user_input)
        print_response(response)


if __name__ == "__main__":
    main()
