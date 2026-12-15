export type Severity = 'error' | 'warning' | 'info'

/** backend の `POST /api/v1/inspections` が返す指摘 1 件。 */
export interface Finding {
  rule: string
  severity: Severity
  /** 資料とノートは id、タグは名前。 */
  targets: string[]
  message: string
}

export interface InspectionResult {
  /** ISO 8601 の実行時刻。 */
  generated_at: string
  counts: { notes: number; sources: number; tags: number }
  findings: Finding[]
}

/** 同じルールの指摘をまとめたもの。 */
export interface RuleGroup {
  rule: string
  severity: Severity
  findings: Finding[]
}
