import type { BatchInput } from '../types'
import { LIMITS } from './limits'

const FIELDS = ['sources', 'notes']

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

/**
 * 一括作成の JSON を読み取る。送る前に画面で示せる誤りだけを調べ、
 * 各項目の内容は backend が検査する。
 */
export function parseBatch(text: string): BatchInput {
  let data: unknown
  try {
    data = JSON.parse(text)
  } catch {
    throw new Error('JSON として読み取れません。')
  }
  if (!isRecord(data) || Object.keys(data).some((key) => !FIELDS.includes(key))) {
    throw new Error('最上位は sources と notes だけを持つオブジェクトにしてください。')
  }
  let count = 0
  for (const field of FIELDS) {
    const items = data[field]
    if (items === undefined) {
      continue
    }
    if (
      !Array.isArray(items) ||
      !items.every((item) => isRecord(item) && typeof item.title === 'string')
    ) {
      throw new Error(`${field} は、title を持つオブジェクトの配列にしてください。`)
    }
    count += items.length
  }
  if (count === 0) {
    throw new Error('作成する資料またはノートがありません。')
  }
  if (count > LIMITS.batchItems) {
    throw new Error(`資料とノートは合計 ${LIMITS.batchItems} 件までです。`)
  }
  // 送るのは整形し直した JSON のため、その大きさで判定する。
  if (new Blob([JSON.stringify(data)]).size > LIMITS.batchBytes) {
    throw new Error('内容が 1 MiB を超えています。分割してください。')
  }
  return data as BatchInput
}
