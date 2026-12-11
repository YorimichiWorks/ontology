import { isSameFrame } from './frame-diff'
import type { Thumbnail } from './types'

/**
 * 監視で取り出したフレームを見て、次に何をするかを決める。
 *
 * - `capture`: 画面が変わったあと落ち着いたので、撮る。
 * - `idle-timeout`: 最後の変化から一定時間、画面が変わらないので、終える。
 * - `wait`: 何もしない。
 */
export type Observation = 'capture' | 'idle-timeout' | 'wait'

/**
 * 画面が変わったら、直後の1回は撮らず、次のフレームでも同じなら撮る。
 * スライドの切り替えやアニメーションの途中を撮らないためである。
 * 撮影済みの画像と同じ画面は、もう一度は撮らない。
 */
export class AutoCaptureDetector {
  private previous: Thumbnail | null = null
  private handled = false
  private lastChangeAt: number

  constructor(
    private readonly idleTimeoutMs: number,
    startedAt: number,
    private readonly isCaptured: (thumbnail: Thumbnail) => boolean,
  ) {
    this.lastChangeAt = startedAt
  }

  observe(thumbnail: Thumbnail, now: number): Observation {
    const previous = this.previous
    this.previous = thumbnail
    if (previous === null || !isSameFrame(previous, thumbnail)) {
      this.lastChangeAt = now
      this.handled = false
      return 'wait'
    }
    if (!this.handled) {
      this.handled = true
      if (!this.isCaptured(thumbnail)) return 'capture'
    }
    return now - this.lastChangeAt >= this.idleTimeoutMs ? 'idle-timeout' : 'wait'
  }
}
