import { useEffect, useState } from 'react'
import { fetchThemes } from '../api/client'
import type { ThemeCount } from '../api/types'
import { OptionChip } from './FormField'
import { Caption } from './Typography'

interface ThemeBrowserProps {
  onSelect: (theme: string) => void
}

// 개수 적은 테마는 백엔드가 이미 "기타" 하나로 합쳐서 내려줌 — 여기서는 그대로
// 버튼만 그리면 됨.
export function ThemeBrowser({ onSelect }: ThemeBrowserProps) {
  const [themes, setThemes] = useState<ThemeCount[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetchThemes()
      .then(setThemes)
      .catch((err) => setError(err instanceof Error ? err.message : '테마 목록을 불러오지 못했습니다.'))
  }, [])

  return (
    <div>
      <span className="font-body text-[14px] font-semibold text-ink-muted-80">테마별로 찾기</span>
      <Caption className="mt-1 text-ink-muted-48">관심 있는 테마를 누르면 ETF 목록을 바로 보여드려요.</Caption>

      <div className="mt-3 flex flex-wrap gap-2">
        {themes === null && !error && <Caption className="text-ink-muted-48">불러오는 중...</Caption>}
        {error && <Caption className="text-ink-muted-48">{error}</Caption>}
        {themes?.map((t) => (
          <OptionChip key={t.theme} onClick={() => onSelect(t.theme)}>
            {t.theme} <span className="text-ink-muted-48">{t.count}</span>
          </OptionChip>
        ))}
      </div>
    </div>
  )
}
