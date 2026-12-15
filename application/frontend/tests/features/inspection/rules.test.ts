import { countBySeverity, groupByRule, ruleLabel } from '@/features/inspection/lib/rules'
import type { Finding } from '@/features/inspection/types'

const finding = (rule: string, severity: Finding['severity'], target = 'x'): Finding => ({
  rule,
  severity,
  targets: [target],
  message: '',
})

describe('検査結果の集計', () => {
  it('重要度ごとに数える', () => {
    const findings = [finding('a', 'error'), finding('b', 'info'), finding('b', 'info')]

    expect(countBySeverity(findings)).toEqual({ error: 1, warning: 0, info: 2 })
  })

  it('ルールごとにまとめ、重要度、件数の順に並べる', () => {
    const findings = [
      finding('info-many', 'info'),
      finding('info-many', 'info'),
      finding('info-many', 'info'),
      finding('warn-few', 'warning'),
      finding('err-one', 'error'),
      finding('warn-many', 'warning'),
      finding('warn-many', 'warning'),
    ]

    expect(groupByRule(findings).map((g) => [g.rule, g.findings.length])).toEqual([
      ['err-one', 1],
      ['warn-many', 2],
      ['warn-few', 1],
      ['info-many', 3],
    ])
  })

  it('未知のルールは ID をそのまま表示する', () => {
    expect(ruleLabel('unused-tag')).toBe('使われていないタグ')
    expect(ruleLabel('future-rule')).toBe('future-rule')
  })
})
