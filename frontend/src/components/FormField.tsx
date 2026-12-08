import type { InputHTMLAttributes, TextareaHTMLAttributes } from 'react'

interface FieldWrapperProps {
  label: string
  hint?: string
  children: React.ReactNode
}

export function FieldWrapper({ label, hint, children }: FieldWrapperProps) {
  return (
    <label className="block">
      <span className="font-body text-[14px] font-semibold text-ink-muted-80">{label}</span>
      <div className="mt-2">{children}</div>
      {hint && <span className="mt-1 block font-body text-[12px] text-ink-muted-48">{hint}</span>}
    </label>
  )
}

type InputProps = InputHTMLAttributes<HTMLInputElement>

// {component.search-input} 그리드 — 44px 높이, 모서리만 둥근 사각형.
export function TextInput(props: InputProps) {
  return (
    <input
      className="h-11 w-full rounded-md border border-hairline bg-surface-pearl px-3 font-body text-[15px] text-ink focus:border-primary"
      {...props}
    />
  )
}

type TextareaProps = TextareaHTMLAttributes<HTMLTextAreaElement>

export function Textarea(props: TextareaProps) {
  return (
    <textarea
      className="w-full rounded-lg border border-hairline bg-canvas px-5 py-4 font-body text-[17px] text-ink focus:border-primary"
      {...props}
    />
  )
}

// {component.configurator-option-chip} — 선택형 옵션 칩(투자성향 선택 등에 사용).
export function OptionChip({
  selected,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { selected?: boolean }) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      className={`rounded-sm border px-3 py-2 font-body text-[13px] font-medium transition-colors ${
        selected
          ? 'border-primary bg-blue-50 text-primary'
          : 'border-hairline bg-white text-ink-muted-80 hover:border-primary'
      }`}
      {...props}
    />
  )
}
