import type { CaptureFrame, CaptureSession, Thumbnail } from '@/features/screen-capture/types'

export const SIZE = 20

/** 全面が同じ明るさの縮小画像。 */
export function solid(value: number): Thumbnail {
  return { width: SIZE, height: SIZE, data: new Uint8Array(SIZE * SIZE).fill(value) }
}

/** 先頭の `count` 画素だけ明るさを変えた画像。 */
export function withChangedPixels(base: Thumbnail, count: number, value = 255): Thumbnail {
  const data = base.data.slice()
  data.fill(value, 0, count)
  return { ...base, data }
}

/** `next()` で、テストが決めた画面を順に返す共有。 */
export function createFakeSession() {
  let current: Thumbnail = solid(0)
  let endedListener: (() => void) | null = null
  const session: CaptureSession & { show(t: Thumbnail): void; end(): void; stopped: boolean } = {
    stream: null,
    stopped: false,
    show(thumbnail) {
      current = thumbnail
    },
    end() {
      endedListener?.()
    },
    async grab(): Promise<CaptureFrame> {
      const thumbnail = current
      return {
        width: 1000,
        height: 500,
        thumbnail,
        toPng: async () => new Blob([thumbnail.data[0]!.toString()], { type: 'image/png' }),
        close: () => {},
      }
    },
    stop() {
      session.stopped = true
    },
    onEnded(listener) {
      endedListener = listener
    },
  }
  return session
}

/** 手で進めるタイマー。`tick()` で1回分の処理を走らせる。 */
export function createFakeTicker() {
  let onTick: (() => void) | null = null
  return {
    start: (_intervalMs: number, callback: () => void) => {
      onTick = callback
      return () => {
        onTick = null
      }
    },
    get running() {
      return onTick !== null
    },
    tick() {
      onTick?.()
    },
  }
}
