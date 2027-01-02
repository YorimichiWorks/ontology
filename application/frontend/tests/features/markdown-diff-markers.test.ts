import { describe, expect, it } from 'vitest'
import { toMarkers } from '@/features/markdown-conversion/diff-markers'

const span = (top: number, bottom: number) => ({ top, bottom })

describe('toMarkers', () => {
  it('削除だけの差分は削除の目印を返す', () => {
    expect(toMarkers([{ deleted: span(50, 100), inserted: null }], 200)).toEqual([
      { kind: 'deleted', top: 25, height: 25 },
    ])
  })

  it('追加だけの差分は追加の目印を返す', () => {
    expect(toMarkers([{ deleted: null, inserted: span(0, 20) }], 200)).toEqual([
      { kind: 'inserted', top: 0, height: 10 },
    ])
  })

  it('書き換えは両方の目印を同じ範囲で返す', () => {
    expect(toMarkers([{ deleted: span(100, 120), inserted: span(100, 160) }], 200)).toEqual([
      { kind: 'deleted', top: 50, height: 30 },
      { kind: 'inserted', top: 50, height: 30 },
    ])
  })

  it('範囲を全体の高さに収める', () => {
    expect(toMarkers([{ deleted: null, inserted: span(-10, 250) }], 200)).toEqual([
      { kind: 'inserted', top: 0, height: 100 },
    ])
  })

  it('差分がないか高さを測れないときは何も返さない', () => {
    expect(toMarkers([], 200)).toEqual([])
    expect(toMarkers([{ deleted: span(0, 10), inserted: null }], 0)).toEqual([])
  })
})
