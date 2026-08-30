import type { ElementType, ReactNode } from 'react'

// 타이포그래피 토큰 프리셋 컴포넌트.
// 조합(사이즈/굵기/자간/줄간격)이 16종이라 유틸 클래스 나열보다 컴포넌트로 관리함.

interface Props {
  children: ReactNode
  className?: string
  as?: ElementType
}

export function HeroDisplay({ children, className = '', as: As = 'h1' }: Props) {
  return (
    <As
      className={`font-display font-semibold text-[56px] leading-[1.07] tracking-[-0.28px] max-md:text-[34px] max-sm:text-[28px] ${className}`}
    >
      {children}
    </As>
  )
}

export function DisplayLg({ children, className = '', as: As = 'h2' }: Props) {
  return (
    <As className={`font-display font-semibold text-[40px] leading-[1.1] max-sm:text-[28px] ${className}`}>
      {children}
    </As>
  )
}

export function DisplayMd({ children, className = '', as: As = 'h3' }: Props) {
  return (
    <As className={`font-body font-semibold text-[34px] leading-[1.47] tracking-[-0.374px] ${className}`}>
      {children}
    </As>
  )
}

export function Lead({ children, className = '', as: As = 'p' }: Props) {
  return (
    <As className={`font-display text-[28px] leading-[1.14] tracking-[0.196px] ${className}`}>{children}</As>
  )
}

export function Tagline({ children, className = '', as: As = 'p' }: Props) {
  return (
    <As className={`font-display font-semibold text-[21px] leading-[1.19] tracking-[0.231px] ${className}`}>
      {children}
    </As>
  )
}

export function BodyStrong({ children, className = '', as: As = 'p' }: Props) {
  return (
    <As className={`font-body font-semibold text-[17px] leading-[1.24] tracking-[-0.374px] ${className}`}>
      {children}
    </As>
  )
}

export function BodyText({ children, className = '', as: As = 'p' }: Props) {
  return (
    <As className={`font-body text-[17px] leading-[1.47] tracking-[-0.374px] ${className}`}>{children}</As>
  )
}

export function Caption({ children, className = '', as: As = 'p' }: Props) {
  return (
    <As className={`font-body text-[14px] leading-[1.43] tracking-[-0.224px] ${className}`}>{children}</As>
  )
}

export function CaptionStrong({ children, className = '', as: As = 'p' }: Props) {
  return (
    <As className={`font-body font-semibold text-[14px] leading-[1.29] tracking-[-0.224px] ${className}`}>
      {children}
    </As>
  )
}

export function FinePrint({ children, className = '', as: As = 'p' }: Props) {
  return (
    <As className={`font-body text-[12px] leading-[1] tracking-[-0.12px] ${className}`}>{children}</As>
  )
}
