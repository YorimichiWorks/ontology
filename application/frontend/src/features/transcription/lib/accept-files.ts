import { ACCEPTED_TYPES, MAX_IMAGE_BYTES, MAX_PDF_BYTES, PDF_TYPE } from './limits'
import type { RejectedFile } from '../types'

/** 本文の再利用には、一覧用の ID ではなく画像の内容を使う。 */
export async function contentKey(file: File): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', await file.arrayBuffer())
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, '0')).join('')
}

export function fileId(file: File): string {
  return `${file.name}|${file.size}|${file.lastModified}`
}

/** ファイル名の自然順(数字を数として比べる)。 */
const collator = new Intl.Collator('ja', { numeric: true })
export function compareNames(a: File, b: File): number {
  return collator.compare(a.name, b.name)
}

export interface AcceptResult {
  accepted: File[]
  rejected: RejectedFile[]
}

/**
 * 追加するファイルを、受け付けるものと除外するものに分ける。
 * accepted は自然順に並べる。existingIds は、すでに一覧にあるもの。
 * PDF のページ数は開くまで分からないため、枚数の上限は expandFiles で確かめる。
 */
export function acceptFiles(
  files: readonly File[],
  existingIds: ReadonlySet<string>,
): AcceptResult {
  const accepted: File[] = []
  const rejected: RejectedFile[] = []
  const seen = new Set(existingIds)

  for (const file of [...files].sort(compareNames)) {
    const reason = rejectReason(file, seen)
    if (reason !== null) {
      rejected.push({ name: file.name, reason })
      continue
    }
    seen.add(fileId(file))
    accepted.push(file)
  }
  return { accepted, rejected }
}

function rejectReason(file: File, seen: ReadonlySet<string>): string | null {
  const isPdf = file.type === PDF_TYPE
  if (!isPdf && !ACCEPTED_TYPES.includes(file.type)) {
    return 'PNG、JPEG、WebP、PDF 以外は処理できません'
  }
  if (file.size === 0) {
    return '空のファイルです'
  }
  const maxBytes = isPdf ? MAX_PDF_BYTES : MAX_IMAGE_BYTES
  if (file.size > maxBytes) {
    return `${maxBytes / 1024 / 1024} MiB を超えています`
  }
  if (seen.has(fileId(file))) {
    return '同じファイルがすでに一覧にあります'
  }
  return null
}
