import { useState } from 'react'
import { ThemeBrowser } from './ThemeBrowser'

interface SidebarProps {
  onSelectTheme: (theme: string) => void
  onSelectRecommend: () => void
  className?: string
}

// ChatGPT류 앱처럼 화면 왼쪽에 붙는 고정 폭 내비게이션. 높이는 호출부에서
// className으로 정함(홈에서는 히어로 높이에 맞춰 나란히, 테마 상세에서는
// 전체 높이로 고정).
// "테마별 보기"/"ETF 추천"은 Category 아래 항목들이고, 앞으로 수익률 계산 등
// 다른 항목이 형제로 추가될 예정. "테마별 보기"만 하위 목록이 있어 클릭해서
// 펼치는 아코디언 형태고, "ETF 추천"은 바로 그 페이지로 이동함.
export function Sidebar({ onSelectTheme, onSelectRecommend, className = '' }: SidebarProps) {
  const [themesOpen, setThemesOpen] = useState(false)

  return (
    <aside className={`flex w-64 shrink-0 flex-col overflow-y-auto bg-surface-sidebar px-5 py-6 ${className}`}>
      <span className="font-body text-[16px] font-bold uppercase tracking-[0.06em] text-white">Category</span>

      <nav className="mt-4 flex flex-col">
        <button
          type="button"
          onClick={onSelectRecommend}
          className="py-1.5 text-left font-body text-[13px] font-medium text-white transition-colors hover:text-primary-on-dark"
        >
          - ETF 추천
        </button>

        <button
          type="button"
          onClick={() => setThemesOpen((open) => !open)}
          className="flex w-full items-center justify-between py-1.5 text-left font-body text-[13px] font-medium text-white transition-colors hover:text-primary-on-dark"
        >
          <span>- 테마별 보기</span>
          <span className="text-body-muted">{themesOpen ? '▾' : '▸'}</span>
        </button>

        {themesOpen && (
          <div className="mt-1 max-h-[180px] overflow-y-auto pl-3">
            <ThemeBrowser onSelect={onSelectTheme} />
          </div>
        )}
      </nav>
    </aside>
  )
}
