import type { Finding, RuleGroup, Severity } from '../types'

export const SEVERITIES: readonly Severity[] = ['error', 'warning', 'info']

export const SEVERITY_LABELS: Record<Severity, string> = {
  error: 'エラー',
  warning: '警告',
  info: '情報',
}

/** ルール ID の表示名。ここにない新しいルールは、ID をそのまま表示する。 */
const RULE_LABELS: Record<string, string> = {
  'unexpected-label': '想定外のラベル',
  'invalid-relationship': '想定外のリレーション',
  'self-loop': '自分自身へのリレーション',
  'duplicate-id': 'ID の重複',
  'missing-property': '必須項目の不足',
  'missing-timestamp': '作成・更新日時の欠落',
  'limit-exceeded': '入力上限の超過',
  'missing-constraint': '一意制約の欠落',
  'duplicate-title': 'タイトルの重複',
  'unused-tag': '使われていないタグ',
  'tag-variant': 'タグの表記ゆれ',
  'isolated-note': '孤立したノート',
  'note-without-reference': '参照元のないノート',
  'source-without-summary': '概要のない資料',
  'unreferenced-source': '参照されていない資料',
}

export function ruleLabel(rule: string): string {
  return RULE_LABELS[rule] ?? rule
}

export function countBySeverity(findings: readonly Finding[]): Record<Severity, number> {
  const counts: Record<Severity, number> = { error: 0, warning: 0, info: 0 }
  for (const finding of findings) {
    counts[finding.severity] += 1
  }
  return counts
}

/** ルールごとにまとめる。重要度の高い順、同じ重要度なら件数の多い順に並べる。 */
export function groupByRule(findings: readonly Finding[]): RuleGroup[] {
  const groups = new Map<string, RuleGroup>()
  for (const finding of findings) {
    const group = groups.get(finding.rule)
    if (group === undefined) {
      groups.set(finding.rule, {
        rule: finding.rule,
        severity: finding.severity,
        findings: [finding],
      })
    } else {
      group.findings.push(finding)
    }
  }
  const rank = (severity: Severity) => SEVERITIES.indexOf(severity)
  return [...groups.values()].sort(
    (a, b) =>
      rank(a.severity) - rank(b.severity) ||
      b.findings.length - a.findings.length ||
      a.rule.localeCompare(b.rule),
  )
}
