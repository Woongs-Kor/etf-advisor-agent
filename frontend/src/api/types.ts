// backend/src/agent/schemas.py, backend/src/news/schemas.py 와 1:1로 대응함.
// 백엔드 스키마가 바뀌면 이 파일도 같이 맞춰줘야 함.

export type ReturnPeriod = '1y' | '3y' | '5y' | '7y' | '10y'
export type ShortTermReturnPeriod = '1w' | '1m' | '3m' | '6m' | '1y'
export type InvestmentPeriod = ShortTermReturnPeriod | ReturnPeriod

export interface RecommendedEtf {
  product_id: string | null
  product_name: string
  company: string
  product_type: string
  is_etf: boolean
  risk_grade: string | null
  total_fee_pct: string | null
  annual_return_pct: Partial<Record<ReturnPeriod, number | null>>
  short_term_return_pct: Partial<Record<ShortTermReturnPeriod, number | null>>
  url: string | null
  reason: string
  investment_period_used: InvestmentPeriod | null
  investment_period_return_pct: number | null
}

export interface NewsItem {
  title: string
  url: string
  pub_date: string | null
}

export interface Holding {
  name: string
  weight_pct: number | null
}

export interface HoldingsResponse {
  product_id: string
  holdings: Holding[]
}

export interface EtfRecommendationResponse {
  risk_profile: string | null
  products: RecommendedEtf[]
  news: NewsItem[]
  follow_up_question: string | null
  disclaimer: string
}

export type RiskProfile = '안정형' | '안정추구형' | '위험중립형' | '적극투자형' | '공격투자형'

export interface ThemeCount {
  theme: string
  count: number
}

export interface ThemeProduct {
  id: string
  product_name: string
  company: string
  risk_grade: string
  total_fee_pct: number | null
  annual_return_pct: Partial<Record<ReturnPeriod, number | null>>
  short_term_return_pct: Partial<Record<ShortTermReturnPeriod, number | null>>
  url: string | null
  theme: string
}

export interface ThemeProductsResponse {
  theme: string
  products: ThemeProduct[]
}
