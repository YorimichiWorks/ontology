import type { ReactNode } from 'react'

/** ラベル、入力欄、文字数の目安を並べる。入力欄は children で渡す。 */
export function FormField({
  id,
  label,
  required,
  count,
  max,
  children,
}: {
  id: string
  label: string
  required?: boolean
  count?: number
  max?: number
  children: ReactNode
}) {
  return (
    <div className="space-y-1.5">
      <div className="flex items-baseline justify-between gap-2">
        <label htmlFor={id} className="text-sm font-medium">
          {label}
          {required === true && <span className="ml-1 text-destructive">*</span>}
        </label>
        {count !== undefined && max !== undefined && (
          <span className="text-xs tabular-nums text-muted-foreground">
            {count} / {max}
          </span>
        )}
      </div>
      {children}
    </div>
  )
}
