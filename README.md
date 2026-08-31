# 광주은행 DC형 퇴직연금 ETF 추천 AI Agent

광주은행 DC형 퇴직연금에서 편입 가능한 ETF/펀드 상품 공시 데이터를 벡터 DB에
저장하고, 사용자의 투자성향·관심 테마에 맞는 상품을 추천 + 참고 뉴스를
붙여주는 RAG 기반 풀스택 AI Agent 프로젝트.

**금융권은 보안상 클라우드/외부 LLM API 호출이 제한되는 경우가 많아, 온프레미스
환경을 가정하고 LLM/임베딩을 전부 로컬 Ollama로 구현.**

> **참고사항**: 이 프로젝트는 광주은행/JB금융지주와 관련이 없는 개인 프로젝트로,
> 투자자문이 아닌 정보 제공용 도구. DC형 위험자산 편입 한도(현재 파악된 바로는
> 70%) 등 일부 수치는 잠정치이며, 정확한 최신 규정은 별도 확인이 필요함.

## 설계 원칙

**"이거 사도 되나요" 같은 질문에, 공시된 상품 정보만으로 참고 답변을 주는
Agent**가 목표. 투자 판단을 대신 내려주지 않고, 없는 데이터를 지어내지도 않음.

- 상품명, 보수, 위험등급, 연평균 수익률 같은 **사실 정보**는 LLM이 답변 텍스트에서
  옮겨 적게 두지 않고, `product_id`가 확정되면 항상 카탈로그 원본(`products.json`)
  으로 덮어씀. LLM은 "왜 이 상품을 추천하는지"만 책임짐.
- 상품 비교/순위/조회(`/compare`, `/rank`, `/lookup`)는 벡터 유사도가 아니라
  결정론적 함수로 계산하고, LLM은 결과를 자연어로 설명만 함.
- 최신 뉴스는 추천 판단에 반영하지 않고, 어디까지나 참고 링크로만 붙임.

## 아키텍처

```
1) Convert      input.xlsx(DC형 퇴직연금 원리금비보장상품 공시) → 상품별 Markdown + products.json
2) Embed        Markdown → 로컬 Ollama(bge-m3) 임베딩 → PostgreSQL(pgvector) 저장
3) Agent        사용자 질의 → LangChain 1.0 create_agent → 벡터 검색 도구 → 로컬 LLM(Kanana)이 답변 생성
                → 별도 추출 단계에서 답변을 구조화 JSON으로 정리 (투자성향/상품 목록을 각각 분리 추출)
4) Catalog      상품 조회·비교·정렬은 products.json 기반 결정론적 함수가 계산 → LLM은 설명 문장만 생성
5) News         관심 테마로 네이버 뉴스 검색 API를 호출해 참고 기사 목록 반환 (추천 판단에는 미반영)
6) Holdings     ETF 구성종목(상위 10개)을 네이버페이 증권에서 클릭 시점에 그때그때 조회 (스냅샷 없음)
7) API          FastAPI가 위 기능을 감싸 POST /recommend·/compare·/rank, GET /lookup·/news·/holdings로 노출
8) Web          React(Vite) 프론트엔드가 엔드포인트를 호출해 사용자에게 보여줌
```

```
[input.xlsx] → [상품별 Markdown + products.json] → [Ollama 임베딩] → [pgvector]
                                                                          │
[React 프론트엔드] → [POST /recommend] → [FastAPI] → [LangChain Agent] ← 유사도 검색 ┘
        │                                     │
        │                          [로컬 LLM: Kanana 2.1B]
        │                                     │
        │                 [구조화 추출 → 카탈로그 원본으로 덮어쓰기 → 추천 JSON]
        │
        ├→ [GET /news] → [네이버 뉴스 검색 API] → [참고 기사 목록]
        │
        └→ [POST /compare, /rank] → [FastAPI] → [결정론적 계산] → [LLM 설명 생성]
```

## 디렉토리 구조

```
etf-advisor-agent/
├── README.md
├── .gitignore
│
├── backend/
│   ├── .env.example           # 환경변수 템플릿 (실제 .env는 git에 커밋하지 않음)
│   ├── requirements.txt
│   ├── input.xlsx              # 원본 공시 데이터 (git에 커밋하지 않음)
│   │
│   ├── sql/
│   │   └── init.sql           # pgvector extension 활성화
│   │
│   ├── src/
│   │   ├── config.py          # .env 로드 및 설정 관리
│   │   │
│   │   ├── db/
│   │   │   └── vectorstore.py # PostgreSQL + pgvector 연결, 청킹/임베딩 적재
│   │   │
│   │   ├── agent/
│   │   │   ├── llm.py         # 로컬 Ollama 채팅/임베딩 모델 초기화
│   │   │   ├── prompts.py     # 시스템 프롬프트
│   │   │   ├── schemas.py     # 구조화 출력 스키마 (Pydantic)
│   │   │   ├── tools.py       # 상품 벡터 검색 LangChain 도구
│   │   │   └── graph.py       # create_agent 조립 + 구조화 추출 단계 처리
│   │   │
│   │   ├── catalog/
│   │   │   ├── data.py        # products.json 로드 및 정확한 조회/필터
│   │   │   ├── schemas.py     # 비교/순위/조회 요청·응답 스키마
│   │   │   └── service.py     # 비교/순위/조회 로직 (결정론적) + LLM 설명 생성
│   │   │
│   │   ├── news/
│   │   │   ├── client.py      # 네이버 뉴스 검색 API 클라이언트
│   │   │   ├── schemas.py     # 뉴스 아이템 스키마
│   │   │   └── service.py     # 실패해도 죽지 않는 안전한 래퍼
│   │   │
│   │   ├── holdings/
│   │   │   ├── client.py      # 네이버페이 증권 ETF 페이지에서 구성종목(상위 10개) 파싱
│   │   │   ├── schemas.py     # 구성종목 응답 스키마
│   │   │   └── service.py     # 실패해도 죽지 않는 안전한 래퍼 (url 없으면 빈 목록)
│   │   │
│   │   └── api/
│   │       └── main.py        # FastAPI 앱 (POST /recommend·/compare·/rank, GET /lookup·/news·/holdings·/themes·/health)
│   │
│   ├── scripts/
│   │   ├── convert_xlsx.py       # input.xlsx → Markdown + products.json 변환 (테마 분류 포함) 실행 진입점
│   │   ├── crawl_etf_returns.py  # ETF 108개의 url·단기 수익률(네이버페이 증권) 크롤링 실행 진입점
│   │   ├── crawl_fund_returns.py # 일반 펀드의 url·단기 수익률을 운용사별로 크롤링 (OOP, 회사별 클래스+레지스트리)
│   │   ├── run_embed.py          # 임베딩 적재 실행 진입점
│   │   ├── run_agent.py          # Agent CLI 실행 진입점
│   │   └── run_api.py            # FastAPI 개발 서버 실행 진입점 (포트 8001)
│   │
│   └── data/
│       ├── products.json           # 변환된 전체 상품 구조화 데이터 (theme, ETF는 url 포함)
│       ├── products/               # 상품별 Markdown 원본
│       └── etf_returns_YYYY-MM-DD.xlsx  # ETF 단기 수익률 스냅샷 (크롤링한 날짜별로 쌓임, git에 커밋하지 않음)
│
└── frontend/
    ├── .env.example            # VITE_API_BASE_URL 등
    ├── index.html
    └── src/
        ├── main.tsx
        ├── App.tsx              # 전체 페이지 조립, 홈/테마별 목록 화면 전환 (라우팅 없이 상태로 전환)
        ├── api/
        │   ├── types.ts         # 백엔드 Pydantic 스키마와 1:1 대응하는 TS 타입
        │   └── client.ts        # fetch 기반 API 클라이언트
        └── components/
            ├── Typography.tsx   # 타이포그래피 프리셋
            ├── Button.tsx       # Primary 버튼
            ├── Tile.tsx         # 풀블리드 라이트/파치먼트/다크 섹션
            ├── UtilityCard.tsx  # 흰 배경 헤어라인 카드
            ├── FormField.tsx    # 입력 필드/옵션 칩
            ├── ReturnBarChart.tsx    # 기간별 수익률 발산 막대그래프 (ETF는 단기, 그 외는 연평균으로 자동 전환)
            ├── HoldingsAccordion.tsx # ETF 구성종목 접기/펼치기 (클릭 시 최초 1회 조회 후 캐시)
            ├── ThemeBrowser.tsx      # 테마 버튼 목록 (개수 적은 테마는 백엔드가 "기타"로 합쳐서 내려줌)
            ├── ThemeProductsPage.tsx # 테마 하나의 ETF 목록 전체 화면 ("기타"는 원래 테마별로 다시 묶어서 표시)
            └── RecommendSection.tsx  # 추천 폼(좌) + 테마별로 찾기(우) + 추천 결과
```

## 기술 스택

**백엔드**
- 데이터 변환: `pandas` + `openpyxl` (엑셀 → Markdown/JSON)
- 벡터 DB: PostgreSQL + `pgvector` (`langchain-postgres`)
- LLM / 임베딩 (온프레미스): [Ollama](https://ollama.com) — 채팅 `kanana-1.5-2.1b-instruct`(Kakao), 임베딩 `bge-m3`(BAAI, 1024차원)
- 에이전트 프레임워크: `langchain>=1.0` (`create_agent`, LangGraph 기반)
- 뉴스 검색: 네이버 뉴스 검색 API (NAVER API HUB)
- ETF 단기 수익률 크롤링: `requests` + `beautifulsoup4` (네이버페이 증권)
- 백엔드 서버: `FastAPI` + `uvicorn`

**프론트엔드**
- `Vite` + `React` + `TypeScript`
- `Tailwind CSS v4`
- 상태관리: React `useState`만 사용
- 라우팅 없음 — 한 페이지 안에서 섹션 전환

## Ollama 설정

```bash
brew install ollama
brew services start ollama

# 채팅 모델 (Kakao Kanana 1.5 2.1B instruct, tool-calling 지원 확인됨)
ollama pull cookieshake/kanana-1.5-2.1b-instruct-2505:Q8_0

# 임베딩 모델 (BAAI bge-m3, 다국어/한국어 지원, 1024차원)
ollama pull bge-m3
```

**작은 모델의 한계**: 모델 크기가 작아 멀티턴 추론에 한계가 있어, 검색+답변 생성과
구조화 추출을 분리하고, 상품 비교/정렬 판단도 Agent Tool이 아닌 별도 엔드포인트로
분리해 안정성을 확보. 투자성향 같은 단순 스칼라 추출도 상품 목록 추출과 한 번에
시키면 누락되는 경우가 있어 별도 호출로 분리.

**속도**: CPU 기준 요청당 수십 초~1분 내외 예상, GPU 사용 시 대폭 단축 예상.

## 데이터 변환

원본(`input.xlsx`)은 DC형 퇴직연금 원리금비보장상품 공시 포맷. ETF(상품명에
"상장지수" 포함)와 일반 펀드/TDF가 섞여 있는 435개 상품 전체를 필터링 없이
그대로 사용(그중 순수 ETF는 108개). 벡터 검색용 Markdown과, 정확한 수치 조회용
`products.json`을 함께 산출. 상품명 키워드 규칙(`convert_xlsx.py`의
`classify_theme`)으로 17개 테마 + 기타로 자동 분류해 `theme` 필드에 채움.

## 단기 수익률 크롤링

공시 데이터(`annual_return_pct`)는 1y/3y/5y/7y/10y 연평균 수익률만 있어, 상장·설정한
지 얼마 안 된 상품은 대부분 비어 있음. 이를 보완하기 위해 상품 상세페이지 url과
1주/1개월/3개월/6개월/1년 단기 수익률을 크롤링해 `short_term_return_pct`로 제공함.

- **ETF 108개** — `crawl_etf_returns.py`. 네이버페이 증권 하나로 전체가 커버됨
  (`etfItemList.nhn` API로 종목코드 매칭 후 상세페이지에서 수익률 추출). 1주 데이터는
  없음.
- **일반 펀드 327개** — `crawl_fund_returns.py`. ETF와 달리 전체를 한 번에 커버하는
  소스가 없어서(펀드다모아/금융투자협회 오픈API는 레거시 WebSquare 방식이라 접근이
  어렵고, 네이버 펀드 섹션은 없어짐) 운용사 홈페이지를 회사별로 따로 뚫음. 상품 수가
  많은 회사부터 순서대로 구현 중 — 미래에셋자산운용(79개), 한국투자신탁운용(35개),
  키움투자운용(26개 중 23개), 한화자산운용(25개)까지 완료. 삼성자산운용(54개)은
  아래 이유로 코드는 있지만 기본적으로 꺼져 있고, KB자산운용은 원인 불명 이슈로
  보류 중. 나머지(신한·카디안·NH-Amundi 등)는 아직 미구현.
  - `FundCompanyCrawler`(추상 클래스)가 검색어 생성·정규화 매칭·진행 로그 등 공통
    흐름을 템플릿 메서드로 관리하고, 회사별 서브클래스(`MiraeAssetCrawler` 등)는 그
    회사 사이트에 맞는 `search()`/`build_url()`/`fetch_returns()`만 구현함.
    `CRAWLERS` 리스트에 클래스를 추가하면 자동으로 크롤링 대상이 됨.
  - `FundCompanyCrawler.match()`는 정규화한 이름의 difflib 유사도만 보지 않고, 2자리
    이상 숫자(예: TDF 만기연도)가 정확히 일치하는 후보로 먼저 걸러냄 — "TDF2050"과
    "TDF2060"처럼 숫자 한 글자만 다른 이름은 나머지가 거의 같아서 유사도만으로는
    걸러지지 않고 실제로 오매칭이 났던 적이 있음.
  - 삼성자산운용은 매칭 로직까지 구현했지만(`SamsungCrawler`) API가 Cloudflare 봇
    차단 뒤에 있어 requests로는 못 뚫음 — Playwright로 브라우저 챌린지를 통과한 뒤
    그 세션 안에서 fetch로 API를 호출하도록 작성함. `pip install playwright &&
    playwright install chromium` 설치 후 `CRAWLERS`에 추가하면 동작함(이 프로젝트를
    작성한 환경에는 playwright를 설치할 수 없어 실행해서 확인은 못 했음 — 처음
    돌릴 때 결과를 꼭 확인할 것). KB자산운용은 검색 API가 검색 건수(`totalCnt`)는
    정확히 세면서 실제 목록(`list`)은 계속 `null`을 반환하는 원인 불명 이슈로 보류
    중.

두 스크립트 모두:
- url과 종목/펀드코드 매칭은 한 번 확정되면 안 바뀌는 정보라 `products.json`에 바로
  덮어씀.
- 단기 수익률은 시점마다 값이 바뀌므로 덮어쓰지 않고, 실행한 날짜가 붙는
  `data/etf_returns_YYYY-MM-DD.xlsx` / `data/fund_returns_YYYY-MM-DD.xlsx`로 쌓음
  (같은 날 다시 돌리면 그날 파일은 덮어씀). product_id가 서로 안 겹쳐서
  `catalog/data.py`가 두 소스의 가장 최근 날짜 스냅샷을 합쳐서 읽음. 최신 값을
  쓰려면 주기적으로 두 스크립트를 다시 실행하면 됨(재실행 시 FastAPI 서버도
  재시작해야 새 스냅샷을 읽음 — `load_products()`가 캐시되어 있음).

## 구조화 출력 (`POST /recommend`)

`backend/src/agent/schemas.py`의 `EtfRecommendationResponse`로 최종 응답이 다음
필드만 채운 JSON으로 정리됨:

```json
{
  "risk_profile": "적극투자형",
  "products": [
    {
      "product_id": "ETF-0134",
      "product_name": "미래에셋TIGER글로벌이노베이션액티브증권상장지수투자신탁",
      "company": "미래에셋운용",
      "product_type": "주식형",
      "risk_grade": "2등급",
      "total_fee_pct": "0.900%",
      "annual_return_pct": { "1y": 34.07, "3y": 27.83, "5y": 16.11, "7y": null, "10y": null },
      "short_term_return_pct": { "1m": -2.1, "3m": 5.4, "6m": 12.8, "1y": 34.07 },
      "url": "https://finance.naver.com/item/main.naver?code=...",
      "reason": "글로벌 혁신 산업(게임, IT, 바이오 등)에 투자"
    }
  ],
  "news": [{ "title": "...", "url": "...", "pub_date": "..." }],
  "follow_up_question": null,
  "disclaimer": "본 답변은 정보 제공을 위한 참고용이며..."
}
```

정보가 부족하면 `products`는 빈 배열, `follow_up_question`에 필요한 정보를 되묻는
질문이 채워짐.

## 테마별로 찾기 (`GET /themes`, `GET /themes/{theme}/products`)

추천 폼 옆에 테마 버튼을 두어, LLM 없이 결정론적으로 테마별 ETF 목록을 바로 보여줌.
`GET /themes`가 버튼에 쓸 이름·개수를 반환하는데, ETF 개수가 2개 이하인 테마는
`THEME_MERGE_THRESHOLD`(catalog/service.py) 기준으로 "기타" 버튼 하나로 합쳐서
내려보냄. `GET /themes/기타/products`를 호출하면 그렇게 묶인 테마들의 상품을 다
모아서 반환하는데, 각 상품의 원래 `theme` 값은 그대로 남겨둬서 프론트엔드가 "기타"
화면 안에서 원래 테마별로 다시 나눠 보여줄 수 있게 함.

## 실행 순서

**백엔드**

```bash
cd backend
cp .env.example .env          # DATABASE_URL, CORS_ALLOWED_ORIGINS 확인 (네이버 API 키는 선택)
pip install -r requirements.txt
# 위 "Ollama 설정"대로 ollama pull 완료된 상태여야 함
# input.xlsx를 backend/ 루트에 위치시킨 뒤

python -m scripts.convert_xlsx        # 1. 엑셀 → Markdown + products.json 변환 (테마 분류 포함)
python -m scripts.run_embed           # 2. 마크다운 → 임베딩 → pgvector 적재
python -m scripts.crawl_etf_returns   # 3. (선택) ETF url·단기 수익률 크롤링
python -m scripts.crawl_fund_returns  # 4. (선택) 일반 펀드 url·단기 수익률 크롤링 (구현된 회사만)
python -m scripts.run_api             # 5. FastAPI 서버 실행 (http://localhost:8001/docs)
```

**프론트엔드** (백엔드가 떠 있는 상태에서, 새 터미널)

```bash
cd frontend
cp .env.example .env           # VITE_API_BASE_URL 확인 (기본값 http://localhost:8001)
npm install
npm run dev                    # http://localhost:5174
```

## 참고

- 네이버 뉴스 검색 API는 2026-06-25 NAVER API HUB 출시 이후 일반 네이버 계정이
  아닌 네이버 클라우드 플랫폼(NCP) 계정으로 발급받아야 함. 키를 비워두면 뉴스
  기능만 비활성화되고 나머지 기능은 정상 동작함.
- Ollama는 로컬 실행이라 API 요청 한도 없음. `run_embed.py`는 이미 적재된 id를
  건너뛰므로, 재실행해도 처음부터 다시 임베딩하지 않음.
- 다른 모델로 바꾸려면 `.env`의 `OLLAMA_CHAT_MODEL`/`OLLAMA_EMBEDDING_MODEL`만
  수정하면 됨. 단, 새 채팅 모델이 Ollama의 tool-calling을 지원하는지 먼저 확인
  필요 — 지원하지 않으면 `400 does not support tools` 에러 발생.
