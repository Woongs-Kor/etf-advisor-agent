import { useEffect, useState } from 'react'
import { RecommendSection } from './components/RecommendSection'
import { Sidebar } from './components/Sidebar'
import { ThemeProductsPage } from './components/ThemeProductsPage'
import { Tile } from './components/Tile'
import { Caption, FinePrint, HeroDisplay, Lead } from './components/Typography'

const SITE_NAME = 'ETF 플래너'

function themeFromUrl(): string | null {
  return new URLSearchParams(window.location.search).get('theme')
}

function App() {
  const [selectedTheme, setSelectedTheme] = useState<string | null>(themeFromUrl)

  // 테마 화면 전환을 브라우저 히스토리에도 남겨서, 크롬 뒤로가기 버튼을 눌러도
  // 홈으로 돌아가게 함 — "처음으로" 버튼과 동작을 통일하기 위해 그 버튼도
  // history.back()을 부르게 하고(아래 handleBack), 여기서는 popstate만 반영함.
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

  function handleBack() {
    if (selectedTheme) {
      window.history.back()
    }
  }

  return (
    <div className="min-h-screen bg-canvas">
      {selectedTheme ? (
        <div className="flex">
          <Sidebar
            onSelectTheme={handleSelectTheme}
            onSelectRecommend={handleSelectRecommend}
            className="sticky top-0 h-screen"
          />
          <div className="min-w-0 flex-1">
            <ThemeProductsPage theme={selectedTheme} onBack={handleBack} />
          </div>
        </div>
      ) : (
        <>
          {/* 히어로는 사이드바와 나눠 갖지 않고 폭 전체를 씀 — 카테고리 사이드바는
              히어로 "아래"부터 시작해서 본문 영역을 따라 쭉 내려감. */}
          <Tile tone="dark" className="text-center !py-16">
            <HeroDisplay className="whitespace-nowrap text-white">개인 맞춤형 ETF 추천</HeroDisplay>
            <Lead className="mx-auto mt-6 max-w-xl font-light text-body-muted">
              광주은행 DC형 퇴직연금 ETF 상품 기반
            </Lead>
          </Tile>

          <div className="flex">
            <Sidebar onSelectTheme={handleSelectTheme} onSelectRecommend={handleSelectRecommend} />
            <div className="min-w-0 flex-1 px-6 py-12">
              <div className="mx-auto max-w-[900px]">
                <RecommendSection />
              </div>
            </div>
          </div>
        </>
      )}

      <footer className="bg-canvas-parchment px-6 py-12 text-ink-muted-80">
        <div className="mx-auto max-w-[980px]">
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
