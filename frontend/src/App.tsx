import { useEffect, useState } from 'react'
import { RecommendSection } from './components/RecommendSection'
import { Sidebar } from './components/Sidebar'
import { ThemeProductsPage } from './components/ThemeProductsPage'
import { Caption, FinePrint } from './components/Typography'

const SITE_NAME = 'ETF 플래너'

function themeFromUrl(): string | null {
  return new URLSearchParams(window.location.search).get('theme')
}

function App() {
  const [selectedTheme, setSelectedTheme] = useState<string | null>(themeFromUrl)

  useEffect(() => {
    function handlePopState() {
      setSelectedTheme(themeFromUrl())
    }
    window.addEventListener('popstate', handlePopState)
    return () => window.removeEventListener('popstate', handlePopState)
  }, [])

  function handleSelectTheme(theme: string) {
    window.history.pushState({}, '', `?theme=${encodeURIComponent(theme)}`)
    setSelectedTheme(theme)
  }

  function handleSelectRecommend() {
    if (selectedTheme) {
      window.history.pushState({}, '', window.location.pathname)
      setSelectedTheme(null)
    }
  }

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="app-header-inner">
          <button type="button" className="app-brand" onClick={handleSelectRecommend}>
            <span className="brand-mark" aria-hidden="true">ETF</span>
            {SITE_NAME}
          </button>
          <span className="app-context">DC형 퇴직연금</span>
        </div>
      </header>

      <main className="app-main">
        <div className="page-intro">
          <h1>{selectedTheme ? `${selectedTheme} 테마 ETF` : '개인 맞춤형 ETF 추천'}</h1>
          <p>
            {selectedTheme
              ? '광주은행 DC형 퇴직연금에서 편입 가능한 ETF를 살펴보세요.'
              : '투자성향과 관심 테마에 맞는 광주은행 DC형 퇴직연금 상품을 찾아보세요.'}
          </p>
        </div>

        <div className="workspace">
          <Sidebar
            onSelectTheme={handleSelectTheme}
            onSelectRecommend={handleSelectRecommend}
            selectedTheme={selectedTheme}
          />
          {selectedTheme ? (
            <ThemeProductsPage key={selectedTheme} theme={selectedTheme} onBack={handleSelectRecommend} />
          ) : (
            <RecommendSection />
          )}
        </div>
      </main>

      <footer className="app-footer">
        <div>
          <Caption className="text-ink-muted-80">
            {SITE_NAME}는 지점 문의 응대를 돕기 위한 내부 정보 제공 도구이며, 투자자문이
            아닙니다. 광주은행 또는 JB금융지주의 공식 서비스가 아닙니다.
          </Caption>
          <FinePrint className="mt-3 text-ink-muted-48">
            본 서비스가 제공하는 정보는 과거 수익률을 근거로 하며 미래 수익을 보장하지
            않습니다. 투자 원금 손실이 발생할 수 있으니 투자 전 반드시 본인의 투자성향과
            목표를 재점검하시기 바랍니다.
          </FinePrint>
        </div>
      </footer>
    </div>
  )
}

export default App
