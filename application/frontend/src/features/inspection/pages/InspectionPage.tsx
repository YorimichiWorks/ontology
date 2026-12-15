import { CircleCheck, ClipboardCheck, LoaderCircle } from 'lucide-react'
import { useMemo, useState } from 'react'
import { PageHeader } from '@/shared/ui'
import { Button } from '@/shared/ui/button'
import { cn } from '@/shared/lib/utils'
import { CountCards } from '../components/CountCards'
import { RuleChart } from '../components/RuleChart'
import { RuleFindings } from '../components/RuleFindings'
import { useInspection } from '../hooks/use-inspection'
import { SEVERITIES, SEVERITY_LABELS, countBySeverity, groupByRule } from '../lib/rules'
import type { Severity } from '../types'

type Filter = Severity | 'all'

export function InspectionPage() {
  const { result, running, errorMessage, run } = useInspection()
  const [filter, setFilter] = useState<Filter>('all')

  const bySeverity = useMemo(() => countBySeverity(result?.findings ?? []), [result])
  const groups = useMemo(
    () =>
      groupByRule(
        (result?.findings ?? []).filter((f) => filter === 'all' || f.severity === filter),
      ),
    [result, filter],
  )

  return (
    <div className="space-y-6">
      <PageHeader
        title="検査"
        description="グラフのデータの不備を調べます。書き込みはせず、指摘は修正の候補として表示します。"
        actions={
          <Button onClick={run} disabled={running}>
            {running ? <LoaderCircle className="animate-spin" /> : <ClipboardCheck />}
            {running ? 'チェック中…' : 'チェック'}
          </Button>
        }
      />

      {errorMessage !== null && (
        <p
          role="alert"
          className="rounded-lg border border-destructive/40 p-3 text-sm text-destructive"
        >
          {errorMessage}
        </p>
      )}

      {result === null && errorMessage === null && (
        <p className="rounded-xl border border-dashed p-8 text-center text-sm text-muted-foreground">
          「チェック」を押すと、グラフ全体を検査します。
        </p>
      )}

      {result !== null && (
        <div className="space-y-6" aria-busy={running}>
          <p className="text-sm text-muted-foreground">
            実行日時: {new Date(result.generated_at).toLocaleString('ja-JP')}
          </p>
          <CountCards counts={result.counts} bySeverity={bySeverity} />

          {result.findings.length === 0 ? (
            <p role="status" className="flex items-center gap-2 rounded-xl border p-4 text-sm">
              <CircleCheck className="size-4 text-emerald-600 dark:text-emerald-400" />
              問題は見つかりませんでした。
            </p>
          ) : (
            <>
              <div role="group" aria-label="重要度で絞り込む" className="flex flex-wrap gap-2">
                {(['all', ...SEVERITIES] as const).map((value) => (
                  <Button
                    key={value}
                    size="sm"
                    variant={filter === value ? 'default' : 'outline'}
                    aria-pressed={filter === value}
                    onClick={() => setFilter(value)}
                    className={cn(filter === value && 'pointer-events-none')}
                  >
                    {value === 'all' ? 'すべて' : SEVERITY_LABELS[value]}
                  </Button>
                ))}
              </div>
              {groups.length === 0 ? (
                <p className="text-sm text-muted-foreground">この重要度の指摘はありません。</p>
              ) : (
                <>
                  <section className="space-y-3" aria-label="ルールごとの件数">
                    <h2 className="text-lg font-semibold">ルールごとの件数</h2>
                    <RuleChart groups={groups} />
                  </section>
                  <section className="space-y-3" aria-label="指摘の一覧">
                    <h2 className="text-lg font-semibold">指摘の一覧</h2>
                    {groups.map((group) => (
                      <RuleFindings key={group.rule} group={group} />
                    ))}
                  </section>
                </>
              )}
            </>
          )}
        </div>
      )}
    </div>
  )
}
