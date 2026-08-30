import { useState } from 'react'
import { recommendEtf } from '../api/client'
import type { EtfRecommendationResponse, RiskProfile } from '../api/types'
import { PrimaryButton } from './Button'
import { FieldWrapper, OptionChip, TextInput } from './FormField'
import { HoldingsAccordion } from './HoldingsAccordion'
import { computeMaxAbsReturn, resolveDisplayReturns, ReturnBarChart, SHORT_TERM_PERIODS } from './ReturnBarChart'
import { ThemeBrowser } from './ThemeBrowser'
import { Tile } from './Tile'
import { BodyText, Caption, DisplayLg, Tagline } from './Typography'
import { UtilityCard } from './UtilityCard'

const RISK_PROFILES: RiskProfile[] = ['안정형', '안정추구형', '위험중립형', '적극투자형', '공격투자형']

interface RecommendSectionProps {
  onSelectTheme: (theme: string) => void
}

function buildMessage(riskProfile: RiskProfile | null, theme: string, purpose: string): string {
  const parts: string[] = []
  if (riskProfile) parts.push(`${riskProfile} 성향`)
  if (purpose.trim()) parts.push(`${purpose.trim()} 목적으로`)
  if (theme.trim()) parts.push(`${theme.trim()} 테마에 투자하고 싶어요`)
  else parts.push('투자하고 싶어요')
  return parts.join(', ')
}

export function RecommendSection({ onSelectTheme }: RecommendSectionProps) {
  const [riskProfile, setRiskProfile] = useState<RiskProfile | null>(null)
  const [theme, setTheme] = useState('')
  const [purpose, setPurpose] = useState('')

  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<EtfRecommendationResponse | null>(null)

  const canSubmit = riskProfile !== null && theme.trim().length > 0

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!canSubmit || loading) return

    setLoading(true)
    setError(null)
    setResult(null)
    try {
      const message = buildMessage(riskProfile, theme, purpose)
      const res = await recommendEtf(message)
      setResult(res)
    } catch (err) {
      setError(err instanceof Error ? err.message : '알 수 없는 오류가 발생했습니다.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <Tile tone="parchment" className="!py-16">
      <DisplayLg>상황에 맞는 ETF를 찾아드려요</DisplayLg>
      <BodyText className="mt-3 text-ink-muted-80">
        투자성향과 관심 테마를 알려주시면 광주은행 DC형 퇴직연금에서 편입 가능한
        상품 중에서 찾아드립니다. 신용/투자 판정이 아닌 정보 제공용입니다.
      </BodyText>

      <div className="mt-8 grid grid-cols-1 gap-10 lg:grid-cols-2">
        <form onSubmit={handleSubmit} className="flex flex-col gap-6">
          <FieldWrapper label="투자성향">
            <div className="flex flex-wrap gap-2">
              {RISK_PROFILES.map((profile) => (
                <OptionChip
                  key={profile}
                  selected={riskProfile === profile}
                  onClick={() => setRiskProfile(profile)}
                >
                  {profile}
                </OptionChip>
              ))}
            </div>
          </FieldWrapper>

          <FieldWrapper label="관심 테마" hint="예: 반도체, 배당주, AI, 안정적인 채권형 등">
            <TextInput
              placeholder="반도체"
              value={theme}
              onChange={(e) => setTheme(e.target.value)}
            />
          </FieldWrapper>

          <FieldWrapper label="투자 목적" hint="선택 사항, 예: 노후 대비, 단기 목돈 마련 등">
            <TextInput
              placeholder="노후 대비"
              value={purpose}
              onChange={(e) => setPurpose(e.target.value)}
            />
          </FieldWrapper>

          <div>
            <PrimaryButton type="submit" disabled={loading || !canSubmit}>
              {loading ? '분석 중...' : 'ETF 추천받기'}
            </PrimaryButton>
            {loading && (
              <Caption className="mt-2 text-ink-muted-48">
                로컬 모델이 상품을 검색하고 있어요. CPU 환경에서는 30초~1분 정도 걸릴 수 있어요.
              </Caption>
            )}
            {!canSubmit && (
              <Caption className="mt-2 text-ink-muted-48">
                투자성향 선택과 관심 테마 입력은 필수입니다.
              </Caption>
            )}
          </div>
        </form>

        <ThemeBrowser onSelect={onSelectTheme} />
      </div>

      {error && (
        <div className="mt-6 rounded-lg border border-hairline bg-canvas p-4">
          <Caption className="text-ink">{error}</Caption>
        </div>
      )}

      {result && (
        <div className="mt-10">
          {result.products.length === 0 ? (
            <UtilityCard>
              <BodyText className="whitespace-pre-line">
                {result.follow_up_question ?? '조건에 맞는 상품을 찾지 못했습니다. 조금 더 구체적으로 알려주세요.'}
              </BodyText>
            </UtilityCard>
          ) : (
            <>
              <Tagline className="mb-4">추천 상품 {result.products.length}건</Tagline>
              <div className="flex flex-col gap-4">
                {(() => {
                  // 상품마다 표시 기간(단기/장기)이 다를 수 있어, 먼저 각 상품이 실제로
                  // 보여줄 값을 정하고, 그 값들 전체에서 절댓값 최댓값을 구해 모든
                  // 차트가 같은 스케일을 공유하게 함.
                  const display = result.products.map(resolveDisplayReturns)
                  const maxAbsReturn = computeMaxAbsReturn(display.map((d) => d.returns))
                  return result.products.map((product, i) => (
                    <div key={i} className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                      <UtilityCard className="flex flex-col">
                        <span className="font-body text-[12px] font-semibold text-primary">
                          {product.company} · {product.product_type}
                        </span>
                        <span className="mt-1 font-body text-[17px] font-semibold text-ink">
                          {product.product_name}
                        </span>
                        {product.is_etf && product.product_id && (
                          <HoldingsAccordion productId={product.product_id} />
                        )}
                        <dl className="mt-3 space-y-1">
                          <div className="flex gap-2">
                            <dt className="w-16 shrink-0 font-body text-[14px] text-ink-muted-48">위험등급</dt>
                            <dd className="font-body text-[14px] text-ink-muted-80">
                              {product.risk_grade ?? '-'}
                            </dd>
                          </div>
                          <div className="flex gap-2">
                            <dt className="w-16 shrink-0 font-body text-[14px] text-ink-muted-48">총보수</dt>
                            <dd className="font-body text-[14px] text-ink-muted-80">
                              {product.total_fee_pct ?? '-'}
                            </dd>
                          </div>
                        </dl>
                        <Caption className="mt-3 grow text-ink-muted-80">{product.reason}</Caption>
                      </UtilityCard>

                      <UtilityCard className="flex flex-col justify-center">
                        <Caption className="mb-2 text-ink-muted-48">
                          {display[i].periods === SHORT_TERM_PERIODS ? '최근 수익률' : '연평균 수익률'}
                        </Caption>
                        <ReturnBarChart
                          periods={display[i].periods}
                          returns={display[i].returns}
                          maxAbsValue={maxAbsReturn}
                        />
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
                  ))
                })()}
              </div>
              {result.follow_up_question && (
                <Caption className="mt-4 whitespace-pre-line text-ink-muted-48">
                  {result.follow_up_question}
                </Caption>
              )}
            </>
          )}

          {result.news.length > 0 && (
            <div className="mt-8 border-t border-hairline pt-6">
              <Tagline className="mb-3">참고사항</Tagline>
              <Caption className="mb-3 text-ink-muted-48">
                아래 뉴스는 참고용이며 추천 상품 선정에는 반영되지 않았습니다.
              </Caption>
              <ul className="space-y-2">
                {result.news.map((item, i) => (
                  <li key={i}>
                    <a
                      href={item.url}
                      target="_blank"
                      rel="noreferrer"
                      className="font-body text-[14px] text-primary hover:underline"
                    >
                      {item.title} →
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <p className="mt-6 font-body text-[10px] leading-[1.3] tracking-[-0.08px] text-ink-muted-48">
            {result.disclaimer}
          </p>
        </div>
      )}
    </Tile>
  )
}
