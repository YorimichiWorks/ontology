import { runPool } from '@/features/transcription/lib/run-pool'
import { deferred } from './helpers'

describe('runPool', () => {
  it('同時に処理するのは最大 3 件で、すべてを処理する', async () => {
    let active = 0
    let peak = 0
    const gates = Array.from({ length: 8 }, () => deferred<void>())
    const processed: number[] = []

    const run = runPool([0, 1, 2, 3, 4, 5, 6, 7], 3, async (n) => {
      active++
      peak = Math.max(peak, active)
      await gates[n]!.promise
      active--
      processed.push(n)
    })
    await vi.waitFor(() => expect(active).toBe(3))
    gates.forEach((gate) => gate.resolve())
    await run

    expect(peak).toBe(3)
    expect([...processed].sort((a, b) => a - b)).toEqual([0, 1, 2, 3, 4, 5, 6, 7])
  })

  it('項目が並列数より少なくても動く。空でも動く', async () => {
    const worker = vi.fn().mockResolvedValue(undefined)

    await runPool([1], 3, worker)
    await runPool([], 3, worker)

    expect(worker).toHaveBeenCalledOnce()
  })

  it('停止の指示があれば、新しい項目を始めない', async () => {
    let stop = false
    const worker = vi.fn(async () => {
      stop = true
    })

    await runPool([1, 2, 3, 4, 5], 1, worker, () => stop)

    expect(worker).toHaveBeenCalledOnce()
  })
})
