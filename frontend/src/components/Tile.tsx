import type { ReactNode } from 'react'

type TileTone = 'light' | 'parchment' | 'dark'

const toneClasses: Record<TileTone, string> = {
  light: 'bg-canvas text-ink',
  parchment: 'bg-canvas-parchment text-ink',
  dark: 'bg-surface-tile-1 text-white',
}

interface TileProps {
  tone?: TileTone
  children: ReactNode
  className?: string
}

// {component.product-tile-*} — 풀블리드 타일. 색 전환 자체가 섹션 구분선 역할을 함(테두리/그림자 없음).
export function Tile({ tone = 'light', children, className = '' }: TileProps) {
  return (
    <section className={`${toneClasses[tone]} px-6 py-20 max-sm:py-12 ${className}`}>
      <div className="mx-auto max-w-[980px]">{children}</div>
    </section>
  )
}
