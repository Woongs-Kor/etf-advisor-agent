import { useState } from 'react'
import { fetchHoldings } from '../api/client'
import type { Holding } from '../api/types'
import { Caption } from './Typography'

interface HoldingsAccordionProps {
  productId: string
}

// 종목 수가 상품마다 달라 항상 펼쳐두면 카드가 들쭉날쭉해지니, 기본은 접어두고
// 클릭했을 때만 그 아래 공간이 펼쳐지며 불러오게 함. 한 번 불러온 뒤에는
// 다시 열 때 재요청하지 않고 캐시해서 씀.
export function HoldingsAccordion({ productId }: HoldingsAccordionProps) {
  const [expanded, setExpanded] = useState(false)
  const [holdings, setHoldings] = useState<Holding[] | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function handleToggle() {
    const next = !expanded
    setExpanded(next)
    if (next && holdings === null && !loading) {
      setLoading(true)
      setError(null)
      try {
        const res = await fetchHoldings(productId)
        setHoldings(res.holdings)
      } catch (err) {
        setError(err instanceof Error ? err.message : '구성종목을 불러오지 못했습니다.')
      } finally {
        setLoading(false)
      }
    }
  }

  return (
    <div className="mt-2">
      <button
        type="button"
        onClick={handleToggle}
        className="flex items-center gap-1 font-body text-[12px] text-ink-muted-48 hover:text-primary"
      >
        {expanded ? '구성종목 접기' : '구성종목 확인'}
        <span className={`inline-block transition-transform duration-200 ${expanded ? 'rotate-180' : ''}`}>▾</span>
      </button>

      <div
        className={`grid transition-all duration-300 ease-in-out ${
          expanded ? 'grid-rows-[1fr] opacity-100' : 'grid-rows-[0fr] opacity-0'
        }`}
      >
        <div className="overflow-hidden">
          <div className="mt-2 rounded-lg bg-canvas-parchment p-3">
            {loading && <Caption className="text-ink-muted-48">불러오는 중...</Caption>}
            {error && <Caption className="text-ink-muted-48">{error}</Caption>}
            {!loading && !error && holdings !== null && holdings.length === 0 && (
              <Caption className="text-ink-muted-48">구성종목 정보가 없습니다.</Caption>
            )}
            {!loading && !error && holdings !== null && holdings.length > 0 && (
              <ul className="space-y-1">
                {holdings.map((h, i) => (
                  <li key={i} className="flex items-center justify-between gap-2">
                    <span className="font-body text-[13px] text-ink-muted-80">{h.name}</span>
                    <span className="font-body text-[13px] text-ink-muted-48">
                      {h.weight_pct !== null ? `${h.weight_pct.toFixed(2)}%` : '-'}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
