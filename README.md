# 개인 맞춤형 ETF 추천 AI Agent

광주은행 DC형 퇴직연금에서 편입 가능한 ETF·펀드 상품을 대상으로, 사용자의
투자성향과 관심 테마에 맞는 상품을 찾아주는 RAG 기반 AI Agent 프로젝트입니다.

> **참고사항**: 이 프로젝트는 광주은행/JB금융지주와 관련이 없는 개인 프로젝트로, 투자자문이 아닌 정보 제공용 도구입니다.

## 프로젝트 소개

퇴직연금으로 ETF에 투자해보고 싶어 하는 고객과 상담할때 혹은 본인의 성향에 맞는 상품을 찾을때 활용하기 위해 만든 프로젝트입니다.

## 1. 프로젝트 개요

### 1.1 개발배경 및 필요성

DC형 퇴직연금은 가입자가 회사가 정해준 상품 목록 안에서 직접 투자상품을 골라야 함
<br>상품 개수가 수 백개가 넘고, 각 상품마다 위험등급·보수·수익률·투자 테마가 제각각이라 비교가 어려움
<br>매번 은행 창구나 콜센터에 문의하기 번거로움

### 1.2 개발 목표 및 주요 내용

투자자문(매수·매도 판단)이 아니라, **공시된 사실 정보를 근거로 후보를 추려주는 정보 제공 도구**로 목표.

- 자연어로 투자성향·관심 테마를 입력하면 조건에 맞는 상품을 추천
- 추천 상품의 수익률·구성종목·보수를 한눈에 비교
- 상품명·보수·위험등급 같은 **사실 정보는 AI가 지어내지 않도록**, 원본 공시 데이터로 항상 덮어써서 정확성을 보장
- 위험성향에 맞는 위험등급만 추리고, 원하는 투자 기간 수익률이 좋은 순으로 정렬(상장 기간이 짧으면 구할 수 있는 가장 긴 기간으로 자동 대체)
- 질문이 너무 막연하면 추천 대신 구체적으로 되물어, 근거 없는 추천을 방지
- 검색 정확도를 사람이 직접 라벨링한 데이터로 정량적으로 측정하고, 실측 기반으로 개선
- 테마별 상품 목록은 별도 버튼으로 구성

### 1.3 세부 시나리오

- 사용자가 웹 페이지에 접속하면 "개인 맞춤형 ETF 추천" 화면이 뜨고, 왼쪽
   사이드바에서 "ETF 추천"과 "테마별 보기" 중 하나를 선택할 수 있습니다.

  **AI 추천을 원하는 경우**
  - 투자성향(안정형~공격투자형) 중 하나를 고르고,
   관심 테마(예: "반도체")와 투자 목적(예: "노후 대비"), 원하는 투자 기간(선택)을 입력한 뒤 "ETF 추천받기"를 누릅니다.
  - AI Agent가 조건에 맞는 상품을 검색해, 상품별로 추천 이유·위험등급·보수·기간별 수익률을 카드 형태로 보여줍니다(질문이 너무 막연하면 추천 대신 구체적으로 되물음).
  - ETF 상품은 카드 안에서 "구성종목 확인"을 눌러 실제 편입된 종목과 비중을 바로 확인할 수 있습니다.

  **테마별로 상품을 직접 보고 싶은 경우** 
   - 사이드바에서 "테마별 보기"를 펼쳐 반도체·AI·배당주 등 테마 중 하나를 클릭하면, 해당 테마에 속한 전체 상품 목록이 바로 뜹니다.

## 2. 상세 설계

### 2.1 시스템 구성도

```
[공시 데이터] → [데이터 변환] → [상품별 문서 + 정형 데이터]
                                            │
                                    [검색 엔진(임베딩)]
                                            │
[프론트엔드] → [백엔드 API] → [AI 상담 Agent] ← 검색 ┘
     │              │                  │
     │              │            [로컬 AI 모델]
     │              │                  │
     │              │        [정형 데이터로 사실 검증 후 응답 정리]
     │              │
     │              ├→ [테마별 상품 조회]
     │              └→ [참고 뉴스 조회]
     │
     ├→ [ETF 추천 화면]
     └→ [테마별 보기 화면]
```

### 2.2 사용자 플로우 차트

```
접속
 │
 ├─ [ETF 추천] 선택 ─▶ 투자성향 선택 ─▶ 관심 테마·투자 기간 입력 ─▶ 추천받기
 │                                                     │
 │                                     추천 상품 카드(사유·위험등급·보수·수익률)
 │                                                     │
 │                                     구성종목 확인(선택) / 참고 뉴스 확인(선택)
 │
 └─ [테마별 보기] 선택 ─▶ 테마 클릭 ─▶ 해당 테마 상품 목록 전체 확인
                                                     │
                                              "처음으로" ─▶ 재시작
```

### 2.3 사용 기술

**AI**
- LangChain 1.0 (`create_agent`, LangGraph 기반) — AI Agent 오케스트레이션
- PostgreSQL + pgvector — 벡터 검색 데이터베이스
- Ollama(온프레미스) — 채팅 모델 `kanana-1.5-2.1b-instruct`(Kakao), 임베딩 모델
  `bge-m3`(BAAI)

**백엔드**
- Python, FastAPI
- pandas / openpyxl — 원본 공시 엑셀 데이터 변환
- requests / BeautifulSoup4 — 수익률·구성종목 크롤링
- 네이버 뉴스 검색 API — 참고 기사 제공

**프론트엔드**
- React + TypeScript + Vite
- Tailwind CSS v4

## 3. 개발 결과

### 3.1 전체 시스템 흐름도

```
1) 변환      공시 데이터 → 상품별 문서(Markdown) + 정형 데이터(JSON)
2) 검색 적재  문서 → 로컬 AI 임베딩 → 벡터DB(PostgreSQL/pgvector) 저장
3) 상담      사용자 질문 → AI Agent → 벡터 검색 → 로컬 AI 모델이 1차 답변 생성
             → 답변에서 상품명·투자성향만 구조화 추출 → 정형 데이터로 사실 필드 덮어쓰기
4) 테마 조회  정형 데이터 기반 결정론적 필터링 (AI 미개입, 즉시 응답)
5) 부가 정보  참고 뉴스(네이버 API), ETF 구성종목(증권 페이지 실시간 조회)
6) 제공      백엔드 API → 웹 프론트엔드 → 사용자
```

*(흐름도 이미지: `img/system-flow.png` 추가 예정)*

### 3.2 데이터베이스 명세서

검색은 벡터 데이터베이스(PostgreSQL + pgvector)를 쓰고, 정확한 수치가 필요한
조회·비교는 별도의 정형 데이터(JSON)를 씁니다 — AI가 숫자를 잘못 옮겨 적는 걸
막기 위해 의도적으로 분리한 구조입니다.

**검색용 벡터 테이블** (`langchain_pg_embedding`)

| 컬럼 | 설명 |
|---|---|
| id (PK) | 문서(청크) 식별자 |
| collection_id (FK) | 소속 컬렉션 |
| document | 임베딩에 사용된 원문 텍스트 |
| embedding | 원문을 수치화한 벡터(1024차원) |
| cmetadata | 상품 id·상품명·운용사·위험등급 등 메타데이터(JSON) |

**상품 정형 데이터** (`products.json`, 파일 기반)

| 필드 | 설명 |
|---|---|
| id | 상품 고유 식별자 |
| product_name / company | 상품명 / 운용사 |
| is_etf / product_type | ETF 여부 / 상품 유형(주식형·채권형 등) |
| theme | 투자 테마(17종 + 기타) |
| risk_grade | 위험등급(1~6등급) |
| total_fee_pct | 총보수(%) |
| annual_return_pct | 기간별(1·3·5·7·10년) 연평균 수익률 |
| short_term_return_pct | 단기(1주~1년) 수익률 (크롤링으로 보완) |
| eligible_tdf | 적격 TDF 여부 |
| url | 상품 상세페이지 링크 |

### 3.3 기능 설명

#### 3.3.1 실행 웹 페이지

- **AI 추천**: 투자성향·관심 테마·투자 목적을 입력하면 조건에 맞는 상품을 카드
  형태로 추천. 추천 이유, 위험등급, 총보수, 기간별 수익률을 함께 표시.
- **위험등급 필터링 + 기간별 정렬**: 위험성향에 맞는 위험등급만 추리고, 원하는
  투자 기간 수익률이 좋은 순으로 정렬. 상장 기간이 짧은 상품은 구할 수 있는 가장
  긴 기간으로 대체하고 그 사실을 화면에 표시.
- **되묻기**: 질문이 막연하면(예: "ETF 추천해줘") 추천 대신 투자성향·테마를
  구체적으로 되물음.
- **구성종목 확인**: ETF 상품 카드에서 클릭 한 번으로 실제 편입 종목과 비중을
  펼쳐서 확인 가능(최초 클릭 시 조회 후 캐시).
- **테마별 보기**: 반도체·AI·배당주 등 17개 테마 버튼으로 AI 없이 즉시 상품
  목록을 탐색. 개수가 적은 테마는 "기타"로 자동 통합.
- **참고 뉴스**: 관심 테마와 관련된 최신 뉴스를 함께 노출(추천 판단에는 미반영).

*(스크린샷: `img/screenshot-recommend.png`, `img/screenshot-theme.png` 추가 예정)*

#### 3.3.2 비교 대시보드

추천 결과 화면에서 상품별 수익률을 막대그래프로 나란히 표시해, 여러 상품의 최근
성과를 한눈에 비교할 수 있습니다(같은 화면의 여러 상품이 동일한 축 기준으로
표시되어 상대 비교가 쉬움). 이 외에도 상품 간 직접 비교·조건별 정렬을 위한
백엔드 API(`/compare`, `/rank`)를 별도로 두어, 필요 시 전용 비교 화면으로 확장할
수 있도록 설계했습니다.

*(스크린샷: `img/screenshot-compare.png` 추가 예정)*

### 3.4 디렉토리 구조

```
etf-advisor-agent/
├── README.md
├── img/                                     # 소개/시연 이미지, 영상 (추가 예정)
│
├── backend/
│   ├── requirements.txt                     # 백엔드 의존성 설치
│   │
│   ├── 📁src/                                # 백엔드 핵심 소스 코드
│   │   ├── config.py
│   │   │
│   │   ├── 📁db/                             # 벡터DB 연결, 청킹/임베딩 적재
│   │   │   └── vectorstore.py
│   │   │
│   │   ├── 📁agent/                          # AI Agent 조립, 검색 도구, 구조화 추출
│   │   │   ├── llm.py
│   │   │   ├── prompts.py
│   │   │   ├── schemas.py
│   │   │   ├── tools.py
│   │   │   ├── graph.py
│   │   │   └── telemetry.py                  # 질의 로그(되묻기 비율 등 집계용)
│   │   │
│   │   ├── 📁catalog/                        # 상품 조회·비교·정렬(결정론적 계산)
│   │   │   ├── data.py
│   │   │   ├── schemas.py
│   │   │   └── service.py
│   │   │
│   │   ├── 📁news/                           # 참고 뉴스 조회
│   │   │   ├── client.py
│   │   │   ├── schemas.py
│   │   │   └── service.py
│   │   │
│   │   ├── 📁holdings/                       # ETF 구성종목 조회
│   │   │   ├── client.py
│   │   │   ├── schemas.py
│   │   │   └── service.py
│   │   │
│   │   └── 📁api/                            # FastAPI 앱
│   │       └── main.py
│   │
│   ├── 📁scripts/                            # 데이터 변환/임베딩/크롤링/서버 실행 스크립트
│   │   ├── convert_xlsx.py
│   │   ├── crawl_etf_returns.py
│   │   ├── crawl_fund_returns.py
│   │   ├── run_embed.py
│   │   ├── run_agent.py
│   │   ├── run_api.py
│   │   └── report_clarification_rate.py      # 되묻기 비율 집계 리포트
│   │
│   ├── 📁eval/                               # 검색 품질 측정(사람 라벨링 기반)
│   │   ├── build_labeling_csv.py
│   │   ├── build_delta_labeling_csv.py
│   │   └── compute_metrics.py
│   │
│   ├── 📁experiments/                        # 검색 설정 비교 실험(청킹·질의 방식·테마 분류 등)
│   │   ├── configs.py
│   │   ├── run.py
│   │   ├── multi_theme.py
│   │   ├── build_multitheme_collection.py
│   │   ├── build_chunk2000_reference_collection.py
│   │   ├── compare_collections.py
│   │   └── theme_fix_before_after.py
│   │
│   └── data/
│       ├── products.json                     # 변환된 전체 상품 데이터
│       └── products/                         # 상품별 문서 원본
│
└── frontend/
    └── 📁src/                                # 프론트엔드 소스 코드
        ├── main.tsx
        ├── App.tsx
        │
        ├── 📁api/                            # 백엔드 API 클라이언트
        │   ├── types.ts
        │   └── client.ts
        │
        └── 📁components/                     # 화면 구성 요소(컴포넌트)
            ├── Typography.tsx
            ├── Button.tsx
            ├── Tile.tsx
            ├── UtilityCard.tsx
            ├── FormField.tsx
            ├── Sidebar.tsx
            ├── ThemeBrowser.tsx
            ├── ThemeProductsPage.tsx
            ├── RecommendSection.tsx
            ├── ReturnBarChart.tsx
            └── HoldingsAccordion.tsx
```

## 4. 설치 및 사용 방법

### 1. 클론 & 가상환경 설정

```bash
git clone <repository-url>
cd etf-advisor-agent
python -m venv venv && source venv/bin/activate   # Windows는 venv\Scripts\activate
```

### 2. 의존성 설치

```bash
cd backend
pip install -r requirements.txt

cd ../frontend
npm install
```

로컬 AI 모델(Ollama)도 함께 필요합니다.

```bash
# macOS
brew install ollama
brew services start ollama
```

```bash
# Linux
curl -fsSL https://ollama.com/install.sh | sh
ollama serve &                 # 백그라운드 실행(또는 systemctl로 서비스 등록)
```

```bash
# 모델 받기 (macOS/Linux 공통)
ollama pull cookieshake/kanana-1.5-2.1b-instruct-2505:Q8_0   # 채팅 모델
ollama pull bge-m3                                            # 임베딩 모델
```

### 3. 환경변수 설정

```bash
# backend
cp backend/.env.example backend/.env
# DATABASE_URL, CORS_ALLOWED_ORIGINS 확인 (뉴스 API 키는 선택)

# frontend
cp frontend/.env.example frontend/.env
# VITE_API_BASE_URL 확인 (기본값 http://localhost:8001)
```

### 실행

```bash
# 백엔드 (원본 공시 엑셀을 backend/ 루트에 위치시킨 뒤)
cd backend
python -m scripts.convert_xlsx        # 1. 엑셀 → 상품 데이터 변환
python -m scripts.run_embed           # 2. 임베딩 → 벡터DB 적재
python -m scripts.run_api             # 3. API 서버 실행 (http://localhost:8001/docs)

# 프론트엔드 (새 터미널)
cd frontend
npm run dev                            # http://localhost:5174
```

### 주기적으로 실행해야 하는 작업

공시 데이터(연평균 수익률)는 상장·설정된 지 얼마 안 된 상품은 비어 있는 경우가
많아, 이를 보완하는 단기 수익률은 시점마다 값이 바뀌는 정보입니다. 아래 두 작업은
**사용할때마다 1회씩 주기적으로 다시 실행**해야 최신 값을 유지할 수 있습니다.

| 작업 | 명령어 | 권장 주기 |
|---|---|---|
| ETF 단기 수익률 크롤링 | `python -m scripts.crawl_etf_returns` | 매일 1회 |
| 일반 펀드 단기 수익률 크롤링 | `python -m scripts.crawl_fund_returns` | 매일 1회 |

크롤링만 새로 받는다고 화면에 바로 반영되지는 않습니다 
<br>상품 데이터가 서버 메모리에 캐시되어 있어서, **크롤링 후에는 FastAPI 서버를 재시작**해야 새로 받은 스냅샷 파일을 다시 읽습니다.

그 외 기능(AI 추천 검색, 테마별 보기, 구성종목 확인, 참고 뉴스)은 매 요청마다
그때그때 즉시 조회하는 구조라 별도의 주기적 실행이 필요 없습니다. 상품 목록
자체가 바뀌는 경우(신규 상품 추가 등)에만 `convert_xlsx` → `run_embed`를
처음부터 다시 실행하면 됩니다.


## 5. 소개 및 시연 영상

*(시연 영상/GIF: `img/demo.mp4` 또는 `img/demo.gif` 추가 예정)*
