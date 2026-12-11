import {
  CHANGED_RATIO_THRESHOLD,
  changedRatio,
  isSameFrame,
  PIXEL_THRESHOLD,
  toGrayscale,
} from '@/features/screen-capture/frame-diff'
import { SIZE, solid, withChangedPixels } from './helpers'

describe('toGrayscale', () => {
  it('RGBA を明るさに変換する', () => {
    const data = new Uint8ClampedArray([255, 255, 255, 255, 0, 0, 0, 255, 255, 0, 0, 255])

    const result = toGrayscale({ width: 3, height: 1, data })

    expect(Array.from(result.data)).toEqual([255, 0, 76])
    expect(result).toMatchObject({ width: 3, height: 1 })
  })
})

describe('isSameFrame', () => {
  const base = solid(100)
  const pixels = SIZE * SIZE
  const allowed = Math.floor(pixels * CHANGED_RATIO_THRESHOLD)

  it('同じ画像は同じ画面とみなす', () => {
    expect(isSameFrame(base, solid(100))).toBe(true)
  })

  it('全体にしきい値以下の明るさのずれ(圧縮ノイズ)があっても同じ画面とみなす', () => {
    expect(isSameFrame(base, solid(100 + PIXEL_THRESHOLD))).toBe(true)
  })

  it('変わった画素がわずか(マウスカーソル程度)なら同じ画面とみなす', () => {
    expect(isSameFrame(base, withChangedPixels(base, allowed))).toBe(true)
  })

  it('変わった画素の割合がしきい値を超えたら別の画面とみなす', () => {
    expect(isSameFrame(base, withChangedPixels(base, allowed + 1))).toBe(false)
  })

  it('スライドが切り替わったら別の画面とみなす', () => {
    expect(isSameFrame(base, solid(200))).toBe(false)
  })

  it('大きさが違う画像は別の画面とみなす', () => {
    const other = { width: SIZE + 1, height: SIZE, data: new Uint8Array((SIZE + 1) * SIZE) }

    expect(changedRatio(base, other)).toBe(1)
  })
})
