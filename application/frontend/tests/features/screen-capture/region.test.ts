import { toRegion, toTabRegion } from '@/features/screen-capture/region'

describe('toRegion', () => {
  it('逆方向のドラッグを、画素の範囲にする', () => {
    expect(toRegion({ x: 0.8, y: 0.8 }, { x: 0.2, y: 0.2 }, 1000, 500)).toEqual({
      x: 200,
      y: 100,
      width: 600,
      height: 300,
      sourceWidth: 1000,
      sourceHeight: 500,
    })
  })

  it('画像の外にはみ出した分は、端で切る', () => {
    expect(toRegion({ x: -0.5, y: -1 }, { x: 2, y: 3 }, 1000, 500)).toMatchObject({
      x: 0,
      y: 0,
      width: 1000,
      height: 500,
    })
  })

  it('小さすぎる範囲は受け付けない', () => {
    expect(toRegion({ x: 0, y: 0 }, { x: 0.031, y: 1 }, 1000, 500)).toBeNull()
    expect(toRegion({ x: 0, y: 0 }, { x: 0.032, y: 1 }, 1000, 500)).not.toBeNull()
  })
})

describe('toTabRegion', () => {
  const area = { from: { x: 0, y: 0 }, to: { x: 0.5, y: 0.5 }, width: 800, height: 400 }

  it('縦横比が同じなら、割合のまま画素にする', () => {
    expect(toTabRegion(area, 1600, 800)).toMatchObject({ x: 0, y: 0, width: 800, height: 400 })
  })

  it('映像の上下に余白がある場合は、その分をずらす', () => {
    expect(toTabRegion(area, 1600, 1000)).toMatchObject({ x: 0, y: 100, width: 800, height: 400 })
  })

  it('映像の左右に余白がある場合は、その分をずらす', () => {
    expect(toTabRegion(area, 2000, 800)).toMatchObject({ x: 200, y: 0, width: 800, height: 400 })
  })
})
