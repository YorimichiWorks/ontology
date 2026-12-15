import { cn } from '@/shared/lib/utils'
import { ruleLabel } from '../lib/rules'
import type { RuleGroup } from '../types'
import { SEVERITY_STYLES } from './SeverityBadge'

/** ルールごとの件数を、横棒で比べる。数値も並べるので、棒は補助である。 */
export function RuleChart({ groups }: { groups: readonly RuleGroup[] }) {
  const max = Math.max(...groups.map((group) => group.findings.length))
  return (
    <ul aria-label="ルールごとの件数" className="space-y-2">
      {groups.map((group) => (
        <li
          key={group.rule}
          className="grid grid-cols-[minmax(8rem,14rem)_1fr_3rem] items-center gap-3 text-sm"
        >
          <span className="truncate">{ruleLabel(group.rule)}</span>
          <span aria-hidden className="h-2 rounded-full bg-muted">
            <span
              className={cn('block h-full rounded-full', SEVERITY_STYLES[group.severity].bar)}
              style={{ width: `${(group.findings.length / max) * 100}%` }}
            />
          </span>
          <span className="text-right tabular-nums">{group.findings.length}</span>
        </li>
      ))}
    </ul>
  )
}
