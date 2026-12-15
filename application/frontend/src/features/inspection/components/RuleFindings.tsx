import { useState } from 'react'
import { Button } from '@/shared/ui/button'
import { ruleLabel } from '../lib/rules'
import type { RuleGroup } from '../types'
import { SeverityBadge } from './SeverityBadge'

/** 1 回に出す件数。指摘が多いときに、画面が長くなりすぎないようにする。 */
export const PAGE_SIZE = 50

/** 1 つのルールの指摘の一覧。見出しを開くと対象とメッセージが出る。 */
export function RuleFindings({ group }: { group: RuleGroup }) {
  const [shown, setShown] = useState(PAGE_SIZE)
  const remaining = group.findings.length - shown
  return (
    <details className="group rounded-xl border bg-card text-card-foreground">
      <summary className="flex cursor-pointer items-center gap-3 px-4 py-3 text-sm font-medium">
        <SeverityBadge severity={group.severity} />
        <span className="flex-1">{ruleLabel(group.rule)}</span>
        <span className="tabular-nums text-muted-foreground">{group.findings.length} 件</span>
      </summary>
      <div className="border-t px-4 py-3">
        <ul className="space-y-1.5 text-sm">
          {group.findings.slice(0, shown).map((finding, index) => (
            <li key={index} className="flex flex-wrap gap-x-3">
              <span className="break-all font-mono text-xs leading-5">
                {finding.targets.join(' → ')}
              </span>
              <span className="text-muted-foreground">{finding.message}</span>
            </li>
          ))}
        </ul>
        {remaining > 0 && (
          <Button
            variant="outline"
            size="sm"
            className="mt-3"
            onClick={() => setShown((count) => count + PAGE_SIZE)}
          >
            さらに表示(残り {remaining} 件)
          </Button>
        )}
      </div>
    </details>
  )
}
