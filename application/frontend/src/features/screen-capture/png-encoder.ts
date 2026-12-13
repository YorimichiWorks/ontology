export interface PngRequest {
  id: number
  bitmap: ImageBitmap
}

export type PngResponse = { id: number; blob: Blob } | { id: number; error: string }

export type EncodePng = (bitmap: ImageBitmap) => Promise<Blob>

interface Pending {
  resolve: (blob: Blob) => void
  reject: (error: Error) => void
}

/**
 * Worker で PNG に変換する関数を作る。渡した画像は Worker に移るため、呼び出し側では使えなくなる。
 *
 * Worker は最初の変換で作り、使い回す。記録を止めた直後の変換も結果を受け取れるよう、
 * 記録ごとには終了しない。Worker が壊れた場合は、待っている変換を失敗させ、次の変換で作り直す。
 */
export function createPngEncoder(createWorker: () => Worker): EncodePng {
  let worker: Worker | null = null
  let nextId = 1
  const pending = new Map<number, Pending>()

  const start = (): Worker => {
    const created = createWorker()
    created.onmessage = (event: MessageEvent<PngResponse>) => {
      const response = event.data
      const waiting = pending.get(response.id)
      pending.delete(response.id)
      if ('blob' in response) waiting?.resolve(response.blob)
      else waiting?.reject(new Error(response.error))
    }
    created.onerror = () => {
      created.terminate()
      worker = null
      pending.forEach(({ reject }) => reject(new Error('PNG に変換できない')))
      pending.clear()
    }
    return created
  }

  return (bitmap) =>
    new Promise<Blob>((resolve, reject) => {
      worker ??= start()
      const id = nextId++
      pending.set(id, { resolve, reject })
      const request: PngRequest = { id, bitmap }
      worker.postMessage(request, [bitmap])
    })
}

export const encodePng = createPngEncoder(
  () => new Worker(new URL('./png.worker.ts', import.meta.url), { type: 'module' }),
)
