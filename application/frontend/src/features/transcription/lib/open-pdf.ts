import { MAX_IMAGE_BYTES } from './limits'

export interface PdfDocument {
  pageCount: number
  /** 1 から始まるページ番号のページを、JPEG にする。 */
  renderPage(page: number): Promise<Blob>
  close(): Promise<void>
}

export type OpenPdf = (file: File) => Promise<PdfDocument>

/** message は、そのまま利用者に見せる理由。 */
export class PdfOpenError extends Error {}

// OCR に適した 300 dpi。PDF の単位は 1/72 インチ。
const RENDER_SCALE = 300 / 72
// 大判のページで canvas とメモリの上限を超えないための、長辺の画素数。
const MAX_SIDE = 4000
// 上限に収まるまで、順に画質を下げる。
const JPEG_QUALITIES = [0.9, 0.75, 0.6]

export const openPdf: OpenPdf = async (file) => {
  // pdf.js は大きいため、PDF を選んだときだけ読み込む。
  const pdfjs = await import('pdfjs-dist/legacy/build/pdf.mjs')
  const port = new Worker(new URL('./pdf.worker.ts', import.meta.url), { type: 'module' })
  // Worker の読み込みに失敗すると pdf.js は待ち続けるため、エラーを拾う。
  const workerFailed = new Promise<never>((_, reject) => {
    port.onerror = () => reject(new Error('PDF の Worker を開始できない'))
  })
  workerFailed.catch(() => {})

  // vite-pdfjs-assets が配信する。版を含むため、長期キャッシュしても混ざらない。
  const assets = new URL(
    `${import.meta.env.BASE_URL}assets/pdfjs-${pdfjs.version}/`,
    document.baseURI,
  ).href
  const worker = pdfjs.PDFWorker.create({ port })
  const close = async () => {
    try {
      // Worker が動いていないと、終了の応答も返らない。
      await Promise.race([task?.destroy(), workerFailed])
    } catch {
      // どのみち Worker ごと破棄する。
    } finally {
      worker.destroy()
      port.terminate()
    }
  }

  let task: ReturnType<typeof pdfjs.getDocument> | undefined
  try {
    task = pdfjs.getDocument({
      data: new Uint8Array(await file.arrayBuffer()),
      worker,
      cMapUrl: `${assets}cmaps/`,
      standardFontDataUrl: `${assets}standard_fonts/`,
      wasmUrl: `${assets}wasm/`,
      // CSP で WebAssembly を許可していないため、JavaScript 版のデコーダーを使う。
      useWasm: false,
    })
    const pdf = await Promise.race([task.promise, workerFailed])

    return {
      pageCount: pdf.numPages,
      close,
      async renderPage(pageNumber) {
        const page = await Promise.race([pdf.getPage(pageNumber), workerFailed])
        const base = page.getViewport({ scale: 1 })
        const scale = Math.min(RENDER_SCALE, MAX_SIDE / Math.max(base.width, base.height))
        const viewport = page.getViewport({ scale })
        const canvas = document.createElement('canvas')
        canvas.width = Math.max(1, Math.floor(viewport.width))
        canvas.height = Math.max(1, Math.floor(viewport.height))
        try {
          // 既定の display は requestAnimationFrame を使い、背面のタブで止まる。
          const rendering = page.render({ canvas, viewport, intent: 'print' })
          await Promise.race([rendering.promise, workerFailed])
          return await toJpeg(canvas)
        } finally {
          page.cleanup()
          // 画素のメモリをすぐに解放する。
          canvas.width = 0
          canvas.height = 0
        }
      },
    }
  } catch (error) {
    await close()
    const name = error instanceof Error ? error.name : ''
    if (name === 'PasswordException') {
      throw new PdfOpenError('パスワード付きの PDF は処理できません')
    }
    if (name === 'InvalidPDFException') {
      throw new PdfOpenError('PDF が壊れているか、PDF ではありません')
    }
    throw error
  }
}

async function toJpeg(canvas: HTMLCanvasElement): Promise<Blob> {
  let blob: Blob | null = null
  for (const quality of JPEG_QUALITIES) {
    blob = await new Promise<Blob | null>((resolve) =>
      canvas.toBlob(resolve, 'image/jpeg', quality),
    )
    if (blob !== null && blob.size <= MAX_IMAGE_BYTES) {
      return blob
    }
  }
  if (blob === null) {
    throw new Error('ページを画像にできない')
  }
  return blob
}
