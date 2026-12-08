import type { ButtonHTMLAttributes } from 'react'

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement>

// {component.button-primary} — Action Blue 버튼(모서리만 둥근 사각형). 시스템 전체에서 유일한 강조색.
export function PrimaryButton({ className = '', ...props }: ButtonProps) {
  return (
    <button
      className={`font-body text-[14px] font-bold rounded-md bg-primary px-[22px] py-[11px] text-white transition-transform active:scale-95 hover:bg-primary-focus disabled:opacity-40 disabled:active:scale-100 ${className}`}
      {...props}
    />
  )
}

// {component.button-secondary} — 고스트 사각 버튼.
export function SecondaryButton({ className = '', ...props }: ButtonProps) {
  return (
    <button
      className={`font-body text-[13px] font-semibold rounded-sm border border-hairline px-3 py-2 text-primary hover:bg-blue-50 transition-transform active:scale-95 ${className}`}
      {...props}
    />
  )
}

// {component.button-dark-utility} — 보조 액션(초기화 등)에 쓰는 다크 유틸리티 버튼.
export function UtilityButton({ className = '', ...props }: ButtonProps) {
  return (
    <button
      className={`font-body text-[14px] rounded-none bg-ink px-[15px] py-[8px] text-white transition-transform active:scale-95 ${className}`}
      {...props}
    />
  )
}
