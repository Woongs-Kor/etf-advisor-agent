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

// {component.search-input} 그리드 — pill 라운딩, 44px 높이.
export function TextInput(props: InputProps) {
  return (
    <input
      className="h-11 w-full rounded-full border border-hairline bg-canvas px-5 font-body text-[17px] text-ink outline-none focus:border-primary"
      {...props}
    />
  )
}

type TextareaProps = TextareaHTMLAttributes<HTMLTextAreaElement>

export function Textarea(props: TextareaProps) {
  return (
    <textarea
      className="w-full rounded-lg border border-hairline bg-canvas px-5 py-4 font-body text-[17px] text-ink outline-none focus:border-primary"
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
      className={`rounded-full px-4 py-3 font-body text-[14px] transition-colors ${
        selected
          ? 'border-2 border-primary-focus bg-canvas text-ink'
          : 'border border-hairline bg-canvas text-ink-muted-80'
      }`}
      {...props}
    />
  )
}
