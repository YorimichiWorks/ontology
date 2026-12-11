import { AutoCaptureDetector } from '@/features/screen-capture/auto-capture-detector'
import { isSameFrame } from '@/features/screen-capture/frame-diff'
import type { Thumbnail } from '@/features/screen-capture/types'
import { solid } from './helpers'

const IDLE_MS = 10_000

/** 撮った画像を覚えておく検出器。`see` で画面と時刻を与える。 */
function setup() {
  const captured: Thumbnail[] = []
  const detector = new AutoCaptureDetector(IDLE_MS, 0, (t) =>
    captured.some((c) => isSameFrame(c, t)),
  )
  const see = (thumbnail: Thumbnail, now: number) => {
    const result = detector.observe(thumbnail, now)
    if (result === 'capture') captured.push(thumbnail)
    return result
  }
  return { see, captured }
}

describe('AutoCaptureDetector', () => {
  it('最初の画面は、次のフレームでも同じなら撮る', () => {
    const { see } = setup()

    expect(see(solid(10), 0)).toBe('wait')
    expect(see(solid(10), 500)).toBe('capture')
  })

  it('同じ画面が続いても、1枚しか撮らない', () => {
    const { see } = setup()
    see(solid(10), 0)
    see(solid(10), 500)

    expect(see(solid(10), 1000)).toBe('wait')
    expect(see(solid(10), 1500)).toBe('wait')
  })

  it('画面が変わっている途中(アニメーション中)は撮らず、落ち着いてから撮る', () => {
    const { see, captured } = setup()
    see(solid(10), 0)
    see(solid(10), 500)

    expect(see(solid(80), 1000)).toBe('wait')
    expect(see(solid(160), 1500)).toBe('wait')
    expect(see(solid(160), 2000)).toBe('capture')
    expect(captured.map((t) => t.data[0])).toEqual([10, 160])
  })

  it('撮影済みの画面に戻っても、もう一度は撮らない', () => {
    const { see, captured } = setup()
    see(solid(10), 0)
    see(solid(10), 500)
    see(solid(200), 1000)
    see(solid(200), 1500)

    see(solid(10), 2000)

    expect(see(solid(10), 2500)).toBe('wait')
    expect(captured).toHaveLength(2)
  })

  it('最後の変化から一定時間、画面が変わらなければ終える', () => {
    const { see } = setup()
    see(solid(10), 0)
    see(solid(10), 500)
    see(solid(200), 3000)
    see(solid(200), 3500)

    expect(see(solid(200), 3000 + IDLE_MS - 1)).toBe('wait')
    expect(see(solid(200), 3000 + IDLE_MS)).toBe('idle-timeout')
  })

  it('最後のページで矢印キーを押しても画面が変わらなければ、そのまま終える', () => {
    const { see, captured } = setup()
    see(solid(10), 0)
    see(solid(10), 500)

    expect(see(solid(10), IDLE_MS)).toBe('idle-timeout')
    expect(captured).toHaveLength(1)
  })
})
