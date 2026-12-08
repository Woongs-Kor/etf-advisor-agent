import type { ReactNode } from 'react'

// {component.store-utility-card} — 흰 배경, 헤어라인 보더, 18px 라운딩. 그림자 없음.
export function UtilityCard({ children, className = '' }: { children: ReactNode; className?: string }) {
  return (
    <div className={`rounded-lg border border-hairline bg-surface-pearl p-4 ${className}`}>{children}</div>
  )
}
