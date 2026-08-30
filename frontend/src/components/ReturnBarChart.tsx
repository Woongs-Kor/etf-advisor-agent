export interface PeriodConfig {
  key: string
  label: string
}

// 단기(ETF는 네이버페이 증권, 일반 펀드는 운용사 사이트 크롤링) — 신규 상장/설정
// 상품도 대부분 값이 있음. 1주는 소스에 따라 없을 수 있음(그 칸만 비워둠).
export const SHORT_TERM_PERIODS: PeriodConfig[] = [
  { key: '1w', label: '1주' },
  { key: '1m', label: '1개월' },
  { key: '3m', label: '3개월' },
  { key: '6m', label: '6개월' },
  { key: '1y', label: '1년' },
]

// 장기(연평균, 공시 데이터) — 단기 수익률이 없는 일반 펀드의 기본값.
export const LONG_TERM_PERIODS: PeriodConfig[] = [
  { key: '1y', label: '1년' },
  { key: '3y', label: '3년' },
  { key: '5y', label: '5년' },
  { key: '7y', label: '7년' },
  { key: '10y', label: '10년' },
]

type ReturnMap = Record<string, number | null | undefined>

// 추천 결과(RecommendedEtf)와 테마별 목록(ThemeProduct) 둘 다 이 두 필드만 있으면
// 그리는 데 충분해서, 특정 타입에 묶지 않고 구조적으로 받음.
interface ReturnSource {
  short_term_return_pct: Partial<Record<string, number | null>>
  annual_return_pct: Partial<Record<string, number | null>>
}

// ETF는 네이버페이 증권 단기 수익률이 있으면 그걸 우선 보여주고(상장 기간이 짧아도
// 값이 있는 경우가 많음), 없으면 공시된 연평균 수익률로 대체함.
export function resolveDisplayReturns(product: ReturnSource): { periods: PeriodConfig[]; returns: ReturnMap } {
  const hasShortTerm = Object.values(product.short_term_return_pct ?? {}).some(
    (v) => v !== null && v !== undefined
  )
  if (hasShortTerm) {
    return { periods: SHORT_TERM_PERIODS, returns: product.short_term_return_pct }
  }
  return { periods: LONG_TERM_PERIODS, returns: product.annual_return_pct }
}

const CHART_HEIGHT = 56 // 0선 위/아래 절반씩
const BAR_WIDTH = 14

// 여러 상품 카드를 나란히 볼 때 막대 길이가 서로 비교 가능하도록, 화면에 실제로
// 보여줄 값들(단기든 장기든) 전체에서 절댓값 최댓값을 구해 모든 차트가 공유함.
export function computeMaxAbsReturn(returnMaps: ReturnMap[]): number {
  const values = returnMaps.flatMap((m) =>
    Object.values(m).filter((v): v is number => v !== null && v !== undefined)
  )
  const max = Math.max(0, ...values.map(Math.abs))
  return max > 0 ? max : 1
}

interface ReturnBarChartProps {
  periods: PeriodConfig[]
  returns: ReturnMap
  maxAbsValue: number
}

export function ReturnBarChart({ periods, returns, maxAbsValue }: ReturnBarChartProps) {
  const half = CHART_HEIGHT / 2

  return (
    <div>
      <div className="relative flex" style={{ height: CHART_HEIGHT }}>
        {/* 0% 기준선 — 모든 막대의 발산 기준이 되는 가운데 선 */}
        <div className="absolute inset-x-0 border-t border-hairline" style={{ top: half }} />
        {periods.map(({ key, label }) => {
          const value = returns[key]
          const hasValue = value !== null && value !== undefined
          const barPx = hasValue ? Math.round((Math.abs(value) / maxAbsValue) * half) : 0
          const isPositive = hasValue && value >= 0

          return (
            <div key={key} className="group relative flex flex-1 flex-col items-center">
              {/* 커스텀 호버 툴팁 — 막대 높이와 무관하게 항상 칸 위쪽에 뜬다 */}
              <div className="pointer-events-none absolute -top-1 left-1/2 z-10 -translate-x-1/2 -translate-y-full whitespace-nowrap rounded-md bg-ink px-2 py-1 font-body text-[11px] font-medium text-canvas opacity-0 transition-opacity duration-150 group-hover:opacity-100">
                {hasValue ? `${label} ${value.toFixed(1)}%` : `${label} 정보 없음`}
              </div>

              {/* 위쪽 절반: 양수 막대가 0선에서 위로 자람 */}
              <div className="flex w-full items-end justify-center" style={{ height: half }}>
                {hasValue && isPositive && (
                  <div
                    className="rounded-t-[4px] bg-primary transition-opacity group-hover:opacity-70"
                    style={{ width: BAR_WIDTH, height: Math.max(barPx, 2) }}
                  />
                )}
              </div>
              {/* 아래쪽 절반: 음수 막대가 0선에서 아래로 자람 */}
              <div className="flex w-full items-start justify-center" style={{ height: half }}>
                {hasValue && !isPositive && (
                  <div
                    className="rounded-b-[4px] bg-primary transition-opacity group-hover:opacity-70"
                    style={{ width: BAR_WIDTH, height: Math.max(barPx, 2) }}
                  />
                )}
              </div>
            </div>
          )
        })}
      </div>
      <div className="mt-1 flex">
        {periods.map(({ key, label }) => (
          <span key={key} className="flex-1 text-center font-body text-[10px] text-ink-muted-48">
            {label}
          </span>
        ))}
      </div>
    </div>
  )
}
