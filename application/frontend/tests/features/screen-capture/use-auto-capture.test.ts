import { act, renderHook } from '@testing-library/react'
import { useAutoCapture } from '@/features/screen-capture/hooks/use-auto-capture'
import type { AutoCaptureOptions } from '@/features/screen-capture/hooks/use-auto-capture'
import { FrameSizeChangedError, toRegion } from '@/features/screen-capture/region'
import { createFakeSession, createFakeTicker, solid } from './helpers'

const IDLE_MS = 10_000

function setup(options: Partial<AutoCaptureOptions> = {}) {
  const session = createFakeSession()
  const ticker = createFakeTicker()
  let clock = 0
  const hook = renderHook(() =>
    useAutoCapture({
      idleTimeoutMs: IDLE_MS,
      startSession: async () => session,
      startTicker: ticker.start,
      now: () => clock,
      ...options,
    }),
  )
  /** 時計を進めてから、タイマーを1回動かし、非同期の処理が終わるのを待つ。 */
  const tick = async (advanceMs = 500) => {
    clock += advanceMs
    await act(async () => ticker.tick())
  }
  return { session, ticker, hook, tick }
}

describe('useAutoCapture', () => {
  let urlCount = 0

  beforeEach(() => {
    urlCount = 0
    URL.createObjectURL = vi.fn(() => `blob:test/${++urlCount}`)
    URL.revokeObjectURL = vi.fn()
  })

  it('画面が変わって落ち着くたびに1枚撮る', async () => {
    const { session, hook, tick } = setup()
    await act(() => hook.result.current.start())
    expect(hook.result.current.status).toBe('recording')

    session.show(solid(10))
    await tick()
    await tick()
    session.show(solid(200))
    await tick()
    await tick()
    await tick()

    expect(hook.result.current.images).toHaveLength(2)
    expect(hook.result.current.images.map((image) => image.url)).toEqual([
      'blob:test/1',
      'blob:test/2',
    ])
  })

  it('一定時間、画面が変わらなければ共有を止めて終える', async () => {
    const { session, ticker, hook, tick } = setup()
    await act(() => hook.result.current.start())
    session.show(solid(10))
    await tick()
    await tick()

    await tick(IDLE_MS)

    expect(hook.result.current.status).toBe('idle')
    expect(hook.result.current.stopReason).toBe('idle-timeout')
    expect(session.stopped).toBe(true)
    expect(ticker.running).toBe(false)
    expect(hook.result.current.images).toHaveLength(1)
  })

  it('停止ボタンで終える', async () => {
    const { session, hook } = setup()
    await act(() => hook.result.current.start())

    act(() => hook.result.current.stop())

    expect(hook.result.current.stopReason).toBe('user')
    expect(session.stopped).toBe(true)
  })

  it('ブラウザ側で共有を止めたら終える', async () => {
    const { session, ticker, hook } = setup()
    await act(() => hook.result.current.start())

    act(() => session.end())

    expect(hook.result.current.status).toBe('idle')
    expect(hook.result.current.stopReason).toBe('ended')
    expect(ticker.running).toBe(false)
  })

  it('共有の選択を取り消したら、エラーを出さずに元に戻る', async () => {
    const { hook } = setup({
      startSession: () => Promise.reject(new DOMException('denied', 'NotAllowedError')),
    })

    await act(() => hook.result.current.start())

    expect(hook.result.current.status).toBe('idle')
    expect(hook.result.current.error).toBeNull()
  })

  it('共有を開始できなかったらエラーを出す', async () => {
    const { hook } = setup({ startSession: () => Promise.reject(new Error('failed')) })

    await act(() => hook.result.current.start())

    expect(hook.result.current.status).toBe('idle')
    expect(hook.result.current.error).toBe('画面の共有を開始できませんでした。')
  })

  it('フレームを取り出せなくなったら、エラーを出して終える', async () => {
    const { session, hook, tick } = setup()
    session.grab = () => Promise.reject(new Error('gone'))
    await act(() => hook.result.current.start())

    await tick()

    expect(hook.result.current.stopReason).toBe('error')
    expect(hook.result.current.error).toBe('画面を取得できませんでした。')
    expect(session.stopped).toBe(true)
  })

  it('削除した画像の画面は、もう一度映れば撮り直す', async () => {
    const { session, hook, tick } = setup()
    await act(() => hook.result.current.start())
    session.show(solid(10))
    await tick()
    await tick()
    const [first] = hook.result.current.images

    act(() => hook.result.current.remove(first!.id))
    session.show(solid(200))
    await tick()
    session.show(solid(10))
    await tick()
    await tick()

    expect(URL.revokeObjectURL).toHaveBeenCalledWith(first!.url)
    expect(hook.result.current.images.map((image) => image.thumbnail.data[0])).toEqual([10])
  })

  it('再開しても、撮影済みの画面は撮らない', async () => {
    const { session, hook, tick } = setup()
    await act(() => hook.result.current.start())
    session.show(solid(10))
    await tick()
    await tick()
    act(() => hook.result.current.stop())

    await act(() => hook.result.current.start())
    await tick()
    await tick()

    expect(hook.result.current.images).toHaveLength(1)
  })

  it('撮影したときだけ onCaptured を呼ぶ(同じ画面で撮らなかったときは呼ばない)', async () => {
    const onCaptured = vi.fn()
    const { session, hook, tick } = setup({ onCaptured })
    await act(() => hook.result.current.start())
    session.show(solid(10))
    await tick()
    await tick()
    await tick()
    session.show(solid(200))
    await tick()
    session.show(solid(10))
    await tick()
    await tick()

    expect(onCaptured).toHaveBeenCalledTimes(1)
  })

  it('PNG への変換が終わる前に onCaptured を呼ぶ', async () => {
    const onCaptured = vi.fn()
    const { session, hook, tick } = setup({ onCaptured })
    const grab = session.grab
    let finishEncoding = () => {}
    session.grab = async () => ({
      ...(await grab()),
      toPng: () =>
        new Promise<Blob>((resolve) => {
          finishEncoding = () => resolve(new Blob())
        }),
    })
    await act(() => hook.result.current.start())
    session.show(solid(10))
    await tick()
    await tick()

    expect(onCaptured).toHaveBeenCalledTimes(1)
    expect(hook.result.current.images).toHaveLength(0)

    await act(async () => finishEncoding())

    expect(hook.result.current.images).toHaveLength(1)
    expect(onCaptured).toHaveBeenCalledTimes(1)
  })

  it('終わったら、理由を付けて onStopped を呼ぶ', async () => {
    const onStopped = vi.fn()
    const { session, hook, tick } = setup({ onStopped })
    await act(() => hook.result.current.start())
    session.show(solid(10))
    await tick()
    await tick()

    await tick(IDLE_MS)

    expect(onStopped).toHaveBeenCalledExactlyOnceWith('idle-timeout')
  })

  it('ページを離れて終わったときは onStopped を呼ばない', async () => {
    const onStopped = vi.fn()
    const { hook } = setup({ onStopped })
    await act(() => hook.result.current.start())

    hook.unmount()

    expect(onStopped).not.toHaveBeenCalled()
  })

  it('すべて削除すると、画像の URL を解放する', async () => {
    const { session, hook, tick } = setup()
    await act(() => hook.result.current.start())
    session.show(solid(10))
    await tick()
    await tick()

    act(() => hook.result.current.clear())

    expect(hook.result.current.images).toEqual([])
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:test/1')
  })

  it('ページを離れたら、共有を止めて画像の URL を解放する', async () => {
    const { session, hook, tick } = setup()
    await act(() => hook.result.current.start())
    session.show(solid(10))
    await tick()
    await tick()

    hook.unmount()

    expect(session.stopped).toBe(true)
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:test/1')
  })
})

describe('自動ページ送り', () => {
  beforeEach(() => {
    URL.createObjectURL = vi.fn(() => 'blob:test')
    URL.revokeObjectURL = vi.fn()
  })

  it('保存後に一度だけ送り、上限の画像を保存したら送らずに停止する', async () => {
    const { session, hook, tick } = setup({ maxImages: 2 })
    session.advance = vi.fn(async () => {})
    await act(() => hook.result.current.start())
    await tick()
    expect(session.advance).not.toHaveBeenCalled()
    await tick()
    expect(hook.result.current.images).toHaveLength(1)
    expect(session.advance).toHaveBeenCalledTimes(1)
    await tick(1500)
    session.show(solid(200))
    await tick()
    await tick()
    expect(hook.result.current.images).toHaveLength(2)
    expect(hook.result.current.stopReason).toBe('limit')
    expect(session.advance).toHaveBeenCalledTimes(1)
    expect(session.stopped).toBe(true)
  })

  it('最終ページで変化がなくてもキーを再送しない', async () => {
    const { session, hook, tick } = setup()
    session.advance = vi.fn(async () => {})
    await act(() => hook.result.current.start())
    await tick()
    await tick()
    await tick(IDLE_MS)
    expect(session.advance).toHaveBeenCalledTimes(1)
    expect(hook.result.current.stopReason).toBe('idle-timeout')
  })

  it('直前でないページと同じ画面は撮って先へ進む', async () => {
    const { session, hook, tick } = setup()
    session.advance = vi.fn(async () => {})
    await act(() => hook.result.current.start())
    for (const value of [0, 100, 0, 200]) {
      session.show(solid(value))
      await tick(1500)
      await tick()
    }
    expect(hook.result.current.images).toHaveLength(4)
    expect(session.advance).toHaveBeenCalledTimes(4)
  })

  it('直前に撮った画像を削除しても、同じ画面のままなら撮り直さない', async () => {
    const { session, hook, tick } = setup()
    session.advance = vi.fn(async () => {})
    await act(() => hook.result.current.start())
    await tick()
    await tick()
    act(() => hook.result.current.remove(hook.result.current.images[0]!.id))
    session.show(solid(100))
    await tick(1500)
    session.show(solid(0))
    await tick()
    await tick()
    expect(hook.result.current.images).toHaveLength(0)
    expect(session.advance).toHaveBeenCalledTimes(1)
  })

  it('PNG の変換中に停止したらキーを送らない', async () => {
    const { session, hook, tick } = setup()
    session.advance = vi.fn(async () => {})
    let finish = () => {}
    const png = new Promise<Blob>((resolve) => {
      finish = () => resolve(new Blob())
    })
    const grab = session.grab
    session.grab = async () => ({ ...(await grab()), toPng: () => png })
    await act(() => hook.result.current.start())
    await tick()
    await tick()
    act(() => hook.result.current.stop())
    await act(async () => finish())
    expect(session.advance).not.toHaveBeenCalled()
  })
})

describe('範囲を指定して撮影', () => {
  const region = toRegion({ x: 0.1, y: 0.2 }, { x: 0.5, y: 0.8 }, 1000, 500)!

  beforeEach(() => {
    URL.createObjectURL = vi.fn(() => 'blob:test')
    URL.revokeObjectURL = vi.fn()
  })

  it('範囲を確定するまで撮らず、確定後はその範囲を取り出す', async () => {
    const { session, ticker, hook, tick } = setup({ selectRegion: true })
    const grab = vi.spyOn(session, 'grab')
    await act(() => hook.result.current.start())
    expect(hook.result.current.status).toBe('selecting')
    expect(hook.result.current.still).toMatchObject({ width: 1000, height: 500 })
    expect(ticker.running).toBe(false)

    await act(async () => hook.result.current.confirmRegion(region))
    expect(hook.result.current.status).toBe('recording')
    expect(hook.result.current.still).toBeNull()
    await tick()
    await tick()

    expect(grab).toHaveBeenLastCalledWith(region)
    expect(hook.result.current.images).toHaveLength(1)
  })

  it('対象タブの上で選んだ範囲があれば、静止画を出さずに記録を始める', async () => {
    const { session, hook, tick } = setup({ selectRegion: true })
    session.area = { from: { x: 0.1, y: 0.2 }, to: { x: 0.5, y: 0.8 }, width: 1000, height: 500 }
    const grab = vi.spyOn(session, 'grab')

    await act(() => hook.result.current.start())
    expect(hook.result.current.status).toBe('recording')
    expect(hook.result.current.still).toBeNull()
    await tick()

    expect(grab).toHaveBeenLastCalledWith(region)
  })

  it('選択中に停止すると、共有を止める', async () => {
    const { session, hook } = setup({ selectRegion: true })
    await act(() => hook.result.current.start())

    act(() => hook.result.current.stop())

    expect(session.stopped).toBe(true)
    expect(hook.result.current.status).toBe('idle')
    expect(hook.result.current.still).toBeNull()
  })

  it('選択中に映像の大きさが変わったら、静止画を撮り直して選び直してもらう', async () => {
    const { session, hook } = setup({ selectRegion: true })
    await act(() => hook.result.current.start())
    const grab = session.grab
    session.grab = async () => ({ ...(await grab()), width: 800 })

    await act(async () => hook.result.current.confirmRegion(region))

    expect(hook.result.current.status).toBe('selecting')
    expect(hook.result.current.still).toMatchObject({ width: 800 })
  })

  it('記録中に映像の大きさが変わったら終える', async () => {
    const { session, hook, tick } = setup({ selectRegion: true })
    await act(() => hook.result.current.start())
    await act(async () => hook.result.current.confirmRegion(region))
    session.grab = () => Promise.reject(new FrameSizeChangedError())

    await tick()

    expect(hook.result.current.stopReason).toBe('resized')
    expect(session.stopped).toBe(true)
  })
})
