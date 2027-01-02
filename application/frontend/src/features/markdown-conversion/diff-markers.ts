export type Span = { top: number; bottom: number }

/** 差分1か所の表示位置。片側に行がない場合、その側は null。 */
export type DiffSpan = { deleted: Span | null; inserted: Span | null }

export type Marker = { kind: 'deleted' | 'inserted'; top: number; height: number }

/** 差分の位置(px)を、全体の高さに対する割合(%)に変換する。 */
export function toMarkers(spans: DiffSpan[], totalHeight: number): Marker[] {
  if (totalHeight <= 0) return []
  const percent = (value: number) => (Math.min(Math.max(value, 0), totalHeight) / totalHeight) * 100

  return spans.flatMap(({ deleted, inserted }) => {
    // 原文とMarkdownは行の高さがそろうので、両側を合わせた範囲を使う。
    const sides = [deleted, inserted].filter((span) => span !== null)
    if (sides.length === 0) return []
    const top = percent(Math.min(...sides.map((span) => span.top)))
    const height = percent(Math.max(...sides.map((span) => span.bottom))) - top
    const marker = (kind: Marker['kind']): Marker => ({ kind, top, height })
    return [...(deleted ? [marker('deleted')] : []), ...(inserted ? [marker('inserted')] : [])]
  })
}
