import type { ConversionProgress, ImageItem, RejectedFile } from '../types'
import { fileId } from './accept-files'
import { MAX_IMAGE_BYTES, MAX_IMAGES, PDF_TYPE } from './limits'
import { PdfOpenError } from './open-pdf'
import type { OpenPdf, PdfDocument } from './open-pdf'

function isPdf(file: File): boolean {
  return file.type === PDF_TYPE
}

function toImageItem(file: File): ImageItem {
  return { id: fileId(file), file, status: 'waiting' }
}

interface ExpandOptions {
  openPdf: OpenPdf
  signal: AbortSignal
  onProgress: (progress: ConversionProgress) => void
}

export interface ExpandResult {
  items: ImageItem[]
  rejected: RejectedFile[]
}

/**
 * PDF を 1 ページ 1 枚の画像に置き換える。画像はそのまま、順序も保つ。
 * 枚数の上限は、実際に追加できた枚数で確かめる。
 * signal が中止されたら途中で返す。その結果は不完全なので、呼び出し側で捨てる。
 */
export async function expandFiles(
  files: readonly File[],
  existingCount: number,
  { openPdf, signal, onProgress }: ExpandOptions,
): Promise<ExpandResult> {
  const items: ImageItem[] = []
  const rejected: RejectedFile[] = []

  for (const file of files) {
    if (signal.aborted) {
      break
    }
    const remaining = MAX_IMAGES - existingCount - items.length
    // 空きがなければ、大きな PDF を開くまでもなく除外する。
    if (remaining <= 0) {
      rejected.push({ name: file.name, reason: `${MAX_IMAGES} 枚を超えるため追加できません` })
      continue
    }
    if (!isPdf(file)) {
      items.push(toImageItem(file))
      continue
    }

    onProgress({ name: file.name, page: 0, pageCount: 0 })
    let pdf: PdfDocument
    try {
      pdf = await openPdf(file)
    } catch (error) {
      const reason = error instanceof PdfOpenError ? error.message : 'PDF を開けませんでした'
      rejected.push({ name: file.name, reason })
      continue
    }
    try {
      // 途中までの本を文字起こしして課金しないよう、入りきらない PDF は丸ごと除外する。
      if (pdf.pageCount > remaining) {
        rejected.push({
          name: file.name,
          reason: `${pdf.pageCount} ページあり、合計 ${MAX_IMAGES} 枚を超えるため追加できません`,
        })
        continue
      }
      await expandPages(file, pdf)
    } finally {
      await pdf.close()
    }
  }
  return { items, rejected }

  async function expandPages(file: File, pdf: PdfDocument) {
    const { pageCount } = pdf
    const digits = Math.max(3, String(pageCount).length)
    // 1 ページの画像が大きいため、メモリを抑えるよう 1 ページずつ変換する。
    for (let page = 1; page <= pageCount && !signal.aborted; page++) {
      onProgress({ name: file.name, page, pageCount })
      const name = `${file.name} p.${String(page).padStart(digits, '0')}`
      try {
        const blob = await pdf.renderPage(page)
        if (blob.size > MAX_IMAGE_BYTES) {
          rejected.push({ name, reason: '変換した画像が大きすぎます' })
          continue
        }
        const sourceId = fileId(file)
        items.push({
          id: `${sourceId}|${page}`,
          sourceId,
          file: new File([blob], name, { type: blob.type, lastModified: file.lastModified }),
          status: 'waiting',
        })
      } catch {
        rejected.push({ name, reason: '画像に変換できませんでした' })
      }
    }
  }
}
