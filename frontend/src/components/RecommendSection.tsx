import { useState } from 'react'
import { recommendEtf } from '../api/client'
import type { EtfRecommendationResponse, InvestmentPeriod, RiskProfile } from '../api/types'
import { PrimaryButton } from './Button'
import { FieldWrapper, OptionChip, TextInput } from './FormField'
import { HoldingsAccordion } from './HoldingsAccordion'
import { computeMaxAbsReturn, resolveDisplayReturns, ReturnBarChart, SHORT_TERM_PERIODS } from './ReturnBarChart'
import { BodyText, Caption, Tagline } from './Typography'
import { UtilityCard } from './UtilityCard'

const RISK_PROFILES: RiskProfile[] = ['안정형', '안정추구형', '위험중립형', '적극투자형', '공격투자형']

const INVESTMENT_PERIODS: { key: InvestmentPeriod; label: string }[] = [
  { key: '1y', label: '1년' },
  { key: '3y', label: '3년' },
  { key: '5y', label: '5년' },
  { key: '7y', label: '7년' },
  { key: '10y', label: '10년' },
]

const PERIOD_LABELS: Record<string, string> = {
  '1w': '1주', '1m': '1개월', '3m': '3개월', '6m': '6개월',
  '1y': '1년', '3y': '3년', '5y': '5년', '7y': '7년', '10y': '10년',
}

function buildMessage(riskProfile: RiskProfile | null, theme: string, purpose: string): string {
  const parts: string[] = []
  if (riskProfile) parts.push(`${riskProfile} 성향`)
  if (purpose.trim()) parts.push(`${purpose.trim()} 목적으로`)
  if (theme.trim()) parts.push(`${theme.trim()} 테마에 투자하고 싶어요`)
  else parts.push('투자하고 싶어요')
  return parts.join(', ')
}

export function RecommendSection() {
  const [riskProfile, setRiskProfile] = useState<RiskProfile | null>(null)
  const [theme, setTheme] = useState('')
  const [purpose, setPurpose] = useState('')
  const [investmentPeriod, setInvestmentPeriod] = useState<InvestmentPeriod | null>(null)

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
      const res = await recommendEtf(message, riskProfile, investmentPeriod)
      setResult(res)
    } catch (err) {
      setError(err instanceof Error ? err.message : '알 수 없는 오류가 발생했습니다.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <>
      <section className="workspace-panel" aria-labelledby="conditions-title">
        <div className="panel-heading">
          <h2 id="conditions-title">투자 조건</h2>
        </div>
        <form onSubmit={handleSubmit} className="panel-content recommendation-form">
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

          <FieldWrapper label="투자 기간" hint="선택 사항, 이 기간 수익률이 좋은 순으로 정렬해드려요">
            <div className="flex flex-wrap gap-2">
              {INVESTMENT_PERIODS.map(({ key, label }) => (
                <OptionChip
                  key={key}
                  selected={investmentPeriod === key}
                  onClick={() => setInvestmentPeriod(investmentPeriod === key ? null : key)}
                >
                  {label}
                </OptionChip>
              ))}
            </div>
          </FieldWrapper>

          <div>
            <PrimaryButton className="w-full" type="submit" disabled={loading || !canSubmit}>
              {loading ? '분석 중...' : 'ETF 추천받기'}
            </PrimaryButton>
            {!canSubmit && (
              <Caption className="mt-2 text-ink-muted-48">
                투자성향 선택과 관심 테마 입력은 필수입니다.
              </Caption>
            )}
          </div>
        </form>
      </section>

      <section className="workspace-panel results-panel" aria-labelledby="results-title" aria-busy={loading}>
        <div className="panel-heading">
          <h2 id="results-title">추천 결과</h2>
          {result && <span className="result-count">{result.products.length}개 상품</span>}
        </div>
        <div className="panel-content">
          {!result && !error && (
            <div className="result-empty" role="status">
              <span className={loading ? 'result-spinner' : 'result-symbol'} aria-hidden="true" />
              <strong>{loading ? '맞춤 ETF를 찾고 있어요' : '아직 추천 결과가 없어요'}</strong>
              <p>{loading
                ? 'CPU 환경에서는 30초~1분 정도 걸릴 수 있어요.'
                : '투자성향과 관심 테마를 입력한 뒤 ETF 추천받기를 눌러주세요.'}</p>
            </div>
          )}
          {error && <p className="result-error" role="alert">{error}</p>}

          {result && (
            <div>
              {result.products.length === 0 ? (
                <UtilityCard>
                  <BodyText className="whitespace-pre-line">
                    {result.follow_up_question ?? '조건에 맞는 상품을 찾지 못했습니다. 조금 더 구체적으로 알려주세요.'}
                  </BodyText>
                </UtilityCard>
              ) : (
                <>
                  <div className="flex flex-col gap-4">
                    {(() => {
                      // 상품마다 표시 기간(단기/장기)이 다를 수 있어, 먼저 각 상품이 실제로
                      // 보여줄 값을 정하고, 그 값들 전체에서 절댓값 최댓값을 구해 모든
                      // 차트가 같은 스케일을 공유하게 함.
                      const display = result.products.map(resolveDisplayReturns)
                      const maxAbsReturn = computeMaxAbsReturn(display.map((d) => d.returns))
                      return result.products.map((product, i) => (
                        <div key={i} className="recommendation-product">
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
                              {product.investment_period_used && (
                                <div className="flex gap-2">
                                  <dt className="w-16 shrink-0 font-body text-[14px] text-ink-muted-48">
                                    {investmentPeriod && product.investment_period_used !== investmentPeriod
                                      ? `${PERIOD_LABELS[investmentPeriod] ?? investmentPeriod} 대신`
                                      : '기준 수익률'}
                                  </dt>
                                  <dd className="font-body text-[14px] text-ink-muted-80">
                                    {PERIOD_LABELS[product.investment_period_used] ?? product.investment_period_used}{' '}
                                    {product.investment_period_return_pct?.toFixed(2)}%
                                    {investmentPeriod && product.investment_period_used !== investmentPeriod && (
                                      <span className="text-ink-muted-48"> (상장 기간이 짧아 대체됨)</span>
                                    )}
                                  </dd>
                                </div>
                              )}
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
        </div>
      </section>
    </>
  )
}
