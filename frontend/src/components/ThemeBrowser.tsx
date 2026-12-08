import { useEffect, useState } from 'react'
import { fetchThemes } from '../api/client'
import type { ThemeCount } from '../api/types'
import { Caption } from './Typography'

interface ThemeBrowserProps {
  onSelect: (theme: string) => void
  selectedTheme: string | null
}

export function ThemeBrowser({ onSelect, selectedTheme }: ThemeBrowserProps) {
  const [themes, setThemes] = useState<ThemeCount[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetchThemes()
      .then(setThemes)
      .catch((err) => setError(err instanceof Error ? err.message : '테마 목록을 불러오지 못했습니다.'))
  }, [])

  if (themes === null && !error) {
    return <Caption className="text-ink-muted-48">불러오는 중...</Caption>
  }
  if (error) {
    return <Caption className="text-ink-muted-48">{error}</Caption>
  }

  return (
    <div className="theme-menu">
      {themes?.map((t) => (
        <button
          key={t.theme}
          type="button"
          onClick={() => onSelect(t.theme)}
          className="theme-button"
          aria-current={selectedTheme === t.theme ? 'page' : undefined}
        >
          <span>{t.theme}</span>
          <span className="text-[11px]">{t.count}</span>
        </button>
      ))}
    </div>
  )
}
