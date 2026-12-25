import type { HttpClient } from '@/api'
import type { OpenPdf } from '@/features/transcription/lib/open-pdf'
import type { ResultStore } from '@/features/transcription/lib/result-store'

export function imageFile(
  name: string,
  options: { type?: string; size?: number; modified?: number } = {},
) {
  const { type = 'image/png', size = 10, modified = 1 } = options
  const bytes = new Uint8Array(size)
  bytes.set(new TextEncoder().encode(name).subarray(0, size))
  const file = new File([bytes], name, { type, lastModified: modified })
  return file
}

export function memoryStore(initial: Record<string, string> = {}): ResultStore & {
  data: Map<string, string>
} {
  const data = new Map(Object.entries(initial))
  return {
    data,
    getMany: async (keys) =>
      new Map(keys.flatMap((key) => (data.has(key) ? [[key, data.get(key)!] as const] : []))),
    put: async (key, text) => {
      data.set(key, text)
    },
    clear: async () => data.clear(),
  }
}

export function fakeClient(overrides: Partial<Record<keyof HttpClient, unknown>> = {}): HttpClient {
  const unused = () => Promise.reject(new Error('unused'))
  return {
    get: unused,
    post: unused,
    put: unused,
    delete: unused,
    postForm: unused,
    ...overrides,
  } as HttpClient
}

/** 呼び出しごとに、解決を手動で制御できる Promise。 */
export function deferred<T>() {
  let resolve!: (value: T) => void
  let reject!: (error: unknown) => void
  const promise = new Promise<T>((res, rej) => {
    resolve = res
    reject = rej
  })
  return { promise, resolve, reject }
}

export const pdfFile = (name: string) => imageFile(name, { type: 'application/pdf' })

/** pageCount ページの PDF を開いたことにする。画像の中身はページごとに変える。 */
export function fakeOpenPdf(pageCount: number) {
  const close = vi.fn(async () => {})
  const renderPage = vi.fn(
    async (page: number) => new Blob([`page ${page}`], { type: 'image/jpeg' }),
  )
  const openPdf = vi.fn<OpenPdf>(async () => ({ pageCount, renderPage, close }))
  return { openPdf, renderPage, close }
}
