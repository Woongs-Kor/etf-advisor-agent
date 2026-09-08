import { useEffect, useState } from 'react'
import { fetchThemes } from '../api/client'
import type { ThemeCount } from '../api/types'
import { Caption } from './Typography'

interface ThemeBrowserProps {
  onSelect: (theme: string) => void
}

// 사이드바(다크 배경) 안에 들어가는 목록이라 버튼 박스 없이 글씨만으로 표시함 —
// 상자형 버튼은 테마 개수(17개+기타)만큼 늘어나면 사이드바에서 너무 커 보임.
export function ThemeBrowser({ onSelect }: ThemeBrowserProps) {
  const [themes, setThemes] = useState<ThemeCount[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetchThemes()
      .then(setThemes)
      .catch((err) => setError(err instanceof Error ? err.message : '테마 목록을 불러오지 못했습니다.'))
  }, [])

  if (themes === null && !error) {
    return <Caption className="text-body-muted">불러오는 중...</Caption>
  }
  if (error) {
    return <Caption className="text-body-muted">{error}</Caption>
  }

  return (
    <div className="flex flex-col">
      {themes?.map((t) => (
        <button
          key={t.theme}
          type="button"
          onClick={() => onSelect(t.theme)}
          className="flex items-center justify-between py-[5px] text-left font-body text-[13px] text-body-muted transition-colors hover:text-white"
        >
          <span>{t.theme}</span>
          <span className="text-[11px]">{t.count}</span>
        </button>
      ))}
    </div>
  )
}
