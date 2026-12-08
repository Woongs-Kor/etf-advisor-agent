import { useState } from 'react'
import { ThemeBrowser } from './ThemeBrowser'

interface SidebarProps {
  onSelectTheme: (theme: string) => void
  onSelectRecommend: () => void
  selectedTheme: string | null
}

export function Sidebar({ onSelectTheme, onSelectRecommend, selectedTheme }: SidebarProps) {
  const [themesOpen, setThemesOpen] = useState(Boolean(selectedTheme))

  return (
    <aside className="workspace-panel sidebar">
      <div className="panel-heading"><h2>상품 탐색</h2></div>
      <nav className="sidebar-nav" aria-label="ETF 메뉴">
        <button
          type="button"
          onClick={onSelectRecommend}
          className="nav-button"
          aria-current={selectedTheme === null ? 'page' : undefined}
        >
          ETF 추천
        </button>
        <button
          type="button"
          onClick={() => setThemesOpen((open) => !open)}
          className="nav-button"
          aria-expanded={themesOpen}
          aria-controls="theme-menu"
        >
          테마별 보기
          <span aria-hidden="true">{themesOpen ? '▾' : '▸'}</span>
        </button>
        <div id="theme-menu" hidden={!themesOpen}>
          {themesOpen && <ThemeBrowser onSelect={onSelectTheme} selectedTheme={selectedTheme} />}
        </div>
      </nav>
    </aside>
  )
}
