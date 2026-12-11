export type StopTicker = () => void

/**
 * 一定の間隔で `onTick` を呼ぶ。止めるには戻り値の関数を呼ぶ。
 *
 * PowerPoint などを前面にするとタブが背後に回り、メインスレッドのタイマーは
 * 1秒に1回以下に間引かれる。それを避けるため Worker のタイマーを使う。
 */
export function startTicker(intervalMs: number, onTick: () => void): StopTicker {
  if (typeof Worker === 'undefined') {
    const id = setInterval(onTick, intervalMs)
    return () => clearInterval(id)
  }
  const worker = new Worker(new URL('./ticker.worker.ts', import.meta.url), { type: 'module' })
  worker.onmessage = () => onTick()
  worker.postMessage(intervalMs)
  return () => worker.terminate()
}
