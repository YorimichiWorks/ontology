import { cn } from '@/shared/lib/utils'
import { SEVERITY_LABELS } from '../lib/rules'
import type { Severity } from '../types'

/** 色だけに頼らず、文字でも重要度を示す。 */
export const SEVERITY_STYLES: Record<Severity, { badge: string; bar: string }> = {
  error: {
    badge: 'border-destructive/40 bg-destructive/10 text-destructive',
    bar: 'bg-destructive',
  },
  warning: {
    badge:
      'border-amber-500/40 bg-amber-500/10 text-amber-700 dark:border-amber-400/40 dark:text-amber-300',
    bar: 'bg-amber-500 dark:bg-amber-400',
  },
  info: {
    badge: 'border-sky-500/40 bg-sky-500/10 text-sky-700 dark:border-sky-400/40 dark:text-sky-300',
    bar: 'bg-sky-500 dark:bg-sky-400',
  },
}

export function SeverityBadge({ severity }: { severity: Severity }) {
  return (
    <span
      className={cn(
        'inline-flex shrink-0 items-center rounded-full border px-2 py-0.5 text-xs font-medium',
        SEVERITY_STYLES[severity].badge,
      )}
    >
      {SEVERITY_LABELS[severity]}
    </span>
  )
}
