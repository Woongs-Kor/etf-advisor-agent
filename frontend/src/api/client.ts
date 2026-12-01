import type {
  EtfRecommendationResponse,
  HoldingsResponse,
  InvestmentPeriod,
  RiskProfile,
  ThemeCount,
  ThemeProductsResponse,
} from './types'

// 배포 시 VITE_API_BASE_URL로 실제 백엔드 도메인을 지정함.
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8001'

export async function recommendEtf(
  message: string,
  riskProfile: RiskProfile | null,
  investmentPeriod: InvestmentPeriod | null
): Promise<EtfRecommendationResponse> {
  const res = await fetch(`${API_BASE_URL}/recommend`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message, risk_profile: riskProfile, investment_period: investmentPeriod }),
  })

  if (!res.ok) {
    const detail = await res.text().catch(() => '')
    throw new Error(`요청이 실패했습니다 (${res.status}). ${detail}`)
  }

  return res.json() as Promise<EtfRecommendationResponse>
}

export async function fetchHoldings(productId: string): Promise<HoldingsResponse> {
  const res = await fetch(`${API_BASE_URL}/holdings?product_id=${encodeURIComponent(productId)}`)

  if (!res.ok) {
    const detail = await res.text().catch(() => '')
    throw new Error(`구성종목 조회가 실패했습니다 (${res.status}). ${detail}`)
  }

  return res.json() as Promise<HoldingsResponse>
}

export async function fetchThemes(): Promise<ThemeCount[]> {
  const res = await fetch(`${API_BASE_URL}/themes`)

  if (!res.ok) {
    const detail = await res.text().catch(() => '')
    throw new Error(`테마 목록 조회가 실패했습니다 (${res.status}). ${detail}`)
  }

  return res.json() as Promise<ThemeCount[]>
}

export async function fetchThemeProducts(theme: string): Promise<ThemeProductsResponse> {
  const res = await fetch(`${API_BASE_URL}/themes/${encodeURIComponent(theme)}/products`)

  if (!res.ok) {
    const detail = await res.text().catch(() => '')
    throw new Error(`테마별 상품 조회가 실패했습니다 (${res.status}). ${detail}`)
  }

  return res.json() as Promise<ThemeProductsResponse>
}
