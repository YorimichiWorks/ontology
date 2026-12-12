import { ACCEPTED_TYPES, MAX_IMAGE_BYTES, MAX_IMAGES } from './limits'
import type { RejectedFile } from '../types'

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
 * accepted は自然順に並べる。existingIds と existingCount は、すでに一覧にあるもの。
 */
export function acceptFiles(
  files: readonly File[],
  existingIds: ReadonlySet<string>,
  existingCount: number,
): AcceptResult {
  const accepted: File[] = []
  const rejected: RejectedFile[] = []
  const seen = new Set(existingIds)

  for (const file of [...files].sort(compareNames)) {
    const reason = rejectReason(file, seen, existingCount + accepted.length)
    if (reason !== null) {
      rejected.push({ name: file.name, reason })
      continue
    }
    seen.add(fileId(file))
    accepted.push(file)
  }
  return { accepted, rejected }
}

function rejectReason(file: File, seen: ReadonlySet<string>, count: number): string | null {
  if (!ACCEPTED_TYPES.includes(file.type)) {
    return 'PNG、JPEG、WebP 以外は処理できません'
  }
  if (file.size === 0) {
    return '空のファイルです'
  }
  if (file.size > MAX_IMAGE_BYTES) {
    return `${MAX_IMAGE_BYTES / 1024 / 1024} MiB を超えています`
  }
  if (seen.has(fileId(file))) {
    return '同じファイルがすでに一覧にあります'
  }
  if (count >= MAX_IMAGES) {
    return `${MAX_IMAGES} 枚を超えるため追加できません`
  }
  return null
}
