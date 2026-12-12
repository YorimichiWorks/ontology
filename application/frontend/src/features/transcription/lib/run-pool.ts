/**
 * items を、最大 concurrency 件ずつ並列に処理する。
 * shouldStop が true を返したら、新しい項目は始めない(処理中のものは完了を待つ)。
 */
export async function runPool<T>(
  items: readonly T[],
  concurrency: number,
  worker: (item: T) => Promise<void>,
  shouldStop: () => boolean = () => false,
): Promise<void> {
  let next = 0
  const lane = async () => {
    while (!shouldStop()) {
      const index = next++
      if (index >= items.length) {
        return
      }
      await worker(items[index]!)
    }
  }
  await Promise.all(Array.from({ length: Math.min(concurrency, items.length) }, lane))
}
