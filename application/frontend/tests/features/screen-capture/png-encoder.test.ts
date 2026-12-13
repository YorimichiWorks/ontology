import { createPngEncoder } from '@/features/screen-capture/png-encoder'
import type { PngRequest, PngResponse } from '@/features/screen-capture/png-encoder'

function createFakeWorker() {
  const worker = {
    requests: [] as PngRequest[],
    terminated: false,
    onmessage: null as ((event: MessageEvent<PngResponse>) => void) | null,
    onerror: null as (() => void) | null,
    postMessage(request: PngRequest) {
      worker.requests.push(request)
    },
    terminate() {
      worker.terminated = true
    },
    reply(response: PngResponse) {
      worker.onmessage?.({ data: response } as MessageEvent<PngResponse>)
    },
  }
  return worker
}

function setup() {
  const workers: ReturnType<typeof createFakeWorker>[] = []
  const encode = createPngEncoder(() => {
    const worker = createFakeWorker()
    workers.push(worker)
    return worker as unknown as Worker
  })
  return { workers, encode }
}

const bitmap = {} as ImageBitmap

describe('createPngEncoder', () => {
  it('Worker を使い回し、返事を対応する変換に渡す', async () => {
    const { workers, encode } = setup()
    const first = encode(bitmap)
    const second = encode(bitmap)
    const [worker] = workers
    const [a, b] = worker!.requests
    const firstBlob = new Blob(['1'])
    const secondBlob = new Blob(['2'])

    worker!.reply({ id: b!.id, blob: secondBlob })
    worker!.reply({ id: a!.id, blob: firstBlob })

    await expect(first).resolves.toBe(firstBlob)
    await expect(second).resolves.toBe(secondBlob)
    expect(workers).toHaveLength(1)
  })

  it('変換に失敗したら reject する', async () => {
    const { workers, encode } = setup()
    const result = encode(bitmap)

    workers[0]!.reply({ id: workers[0]!.requests[0]!.id, error: 'failed' })

    await expect(result).rejects.toThrow('failed')
  })

  it('Worker が壊れたら待っている変換を失敗させ、次の変換で作り直す', async () => {
    const { workers, encode } = setup()
    const result = encode(bitmap)

    workers[0]!.onerror?.()

    await expect(result).rejects.toThrow()
    expect(workers[0]!.terminated).toBe(true)
    void encode(bitmap)
    expect(workers).toHaveLength(2)
  })
})
