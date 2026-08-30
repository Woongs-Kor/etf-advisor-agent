import { useEffect, useState } from 'react'
import { fetchThemeProducts } from '../api/client'
import type { ThemeProduct } from '../api/types'
import { SecondaryButton } from './Button'
import { HoldingsAccordion } from './HoldingsAccordion'
import { computeMaxAbsReturn, resolveDisplayReturns, ReturnBarChart, SHORT_TERM_PERIODS } from './ReturnBarChart'
import { Tile } from './Tile'
import { BodyText, Caption, DisplayLg, Tagline } from './Typography'
import { UtilityCard } from './UtilityCard'

interface ThemeProductsPageProps {
  theme: string
  onBack: () => void
}

function ProductRow({ product, maxAbsReturn }: { product: ThemeProduct; maxAbsReturn: number }) {
  const display = resolveDisplayReturns(product)
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
      <UtilityCard className="flex flex-col">
        <span className="font-body text-[12px] font-semibold text-primary">{product.company}</span>
        <span className="mt-1 font-body text-[17px] font-semibold text-ink">{product.product_name}</span>
        <HoldingsAccordion productId={product.id} />
        <dl className="mt-3 space-y-1">
          <div className="flex gap-2">
            <dt className="w-16 shrink-0 font-body text-[14px] text-ink-muted-48">위험등급</dt>
            <dd className="font-body text-[14px] text-ink-muted-80">{product.risk_grade}</dd>
          </div>
          <div className="flex gap-2">
            <dt className="w-16 shrink-0 font-body text-[14px] text-ink-muted-48">총보수</dt>
            <dd className="font-body text-[14px] text-ink-muted-80">
              {product.total_fee_pct !== null ? `${product.total_fee_pct.toFixed(3)}%` : '-'}
            </dd>
          </div>
        </dl>
      </UtilityCard>

      <UtilityCard className="flex flex-col justify-center">
        <Caption className="mb-2 text-ink-muted-48">
          {display.periods === SHORT_TERM_PERIODS ? '최근 수익률' : '연평균 수익률'}
        </Caption>
        <ReturnBarChart periods={display.periods} returns={display.returns} maxAbsValue={maxAbsReturn} />
        {product.url && (
          <a
            href={product.url}
            target="_blank"
            rel="noreferrer"
            className="mt-3 font-body text-[12px] text-primary hover:underline"
          >
            자세한 사항은 여기서 →
          </a>
        )}
      </UtilityCard>
    </div>
  )
}

export function ThemeProductsPage({ theme, onBack }: ThemeProductsPageProps) {
  const [products, setProducts] = useState<ThemeProduct[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setProducts(null)
    setError(null)
    fetchThemeProducts(theme)
      .then((res) => setProducts(res.products))
      .catch((err) => setError(err instanceof Error ? err.message : '상품 목록을 불러오지 못했습니다.'))
  }, [theme])

  // "기타"는 개수가 적어 따로 버튼을 두지 않은 여러 테마를 모아둔 것이라, 원래
  // 테마별로 다시 묶어서 어떤 게 어떤 테마인지 알아볼 수 있게 보여줌.
  const groups: Array<{ label: string; items: ThemeProduct[] }> =
    products === null
      ? []
      : theme === '기타'
        ? Array.from(new Set(products.map((p) => p.theme))).map((label) => ({
            label,
            items: products.filter((p) => p.theme === label),
          }))
        : [{ label: theme, items: products }]

  const maxAbsReturn = products ? computeMaxAbsReturn(products.map((p) => resolveDisplayReturns(p).returns)) : 1

  return (
    <Tile tone="parchment" className="!py-16">
      <SecondaryButton onClick={onBack}>← 처음으로</SecondaryButton>

      <DisplayLg className="mt-6">{theme} 테마 ETF</DisplayLg>
      <BodyText className="mt-3 text-ink-muted-80">
        광주은행 DC형 퇴직연금에서 편입 가능한 {theme} 테마 ETF 목록입니다. 투자자문이 아닌 정보
        제공용입니다.
      </BodyText>

      <div className="mt-10">
        {products === null && !error && <BodyText className="text-ink-muted-48">불러오는 중...</BodyText>}
        {error && <BodyText className="text-ink-muted-48">{error}</BodyText>}
        {products !== null && products.length === 0 && (
          <UtilityCard>
            <BodyText>해당 테마의 ETF를 찾지 못했습니다.</BodyText>
          </UtilityCard>
        )}

        {groups.map((group) => (
          <div key={group.label} className="mb-10 last:mb-0">
            {theme === '기타' && <Tagline className="mb-4">{group.label}</Tagline>}
            <div className="flex flex-col gap-4">
              {group.items.map((product) => (
                <ProductRow key={product.id} product={product} maxAbsReturn={maxAbsReturn} />
              ))}
            </div>
          </div>
        ))}
      </div>
    </Tile>
  )
}
