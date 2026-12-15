import { SEVERITIES, SEVERITY_LABELS } from '../lib/rules'
import type { InspectionResult, Severity } from '../types'

function Card({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-xl border bg-card p-4 text-card-foreground">
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="mt-1 text-2xl font-semibold tabular-nums">{value.toLocaleString('ja-JP')}</dd>
    </div>
  )
}

/** 検査した件数と、重要度ごとの指摘の件数。 */
export function CountCards({
  counts,
  bySeverity,
}: {
  counts: InspectionResult['counts']
  bySeverity: Record<Severity, number>
}) {
  return (
    <div className="space-y-3">
      <dl aria-label="検査した件数" className="grid grid-cols-3 gap-3">
        <Card label="ノート" value={counts.notes} />
        <Card label="資料" value={counts.sources} />
        <Card label="タグ" value={counts.tags} />
      </dl>
      <dl aria-label="指摘の件数" className="grid grid-cols-3 gap-3">
        {SEVERITIES.map((severity) => (
          <Card key={severity} label={SEVERITY_LABELS[severity]} value={bySeverity[severity]} />
        ))}
      </dl>
    </div>
  )
}
