import type { Entry, KnowledgeType } from '../types'

export const TYPES: { type: KnowledgeType; label: string }[] = [
  { type: 'notes', label: 'ノート' },
  { type: 'sources', label: '資料' },
  { type: 'tags', label: 'タグ' },
]

export function isKnowledgeType(value: string | undefined): value is KnowledgeType {
  return TYPES.some((item) => item.type === value)
}

const SEGMENT: Record<Entry['type'], KnowledgeType> = {
  note: 'notes',
  source: 'sources',
  tag: 'tags',
}

/** 詳細のパス。絞り込みの条件は search で引き継ぐ。 */
export function detailPath(type: Entry['type'], id: string, search = ''): string {
  return `/knowledge/${SEGMENT[type]}/${encodeURIComponent(id)}${search}`
}

export function listPath(type: KnowledgeType, search = ''): string {
  return `/knowledge/${type}${search}`
}

export function createPath(type: 'notes' | 'sources', search = ''): string {
  return `/knowledge/new/${type}${search}`
}

/** 一括作成の画面。type は、左に出す一覧の種別。 */
export function importPath(type: 'notes' | 'sources', search = ''): string {
  return `/knowledge/import/${type}${search}`
}

/** http(s) 以外(javascript: など)は、リンクにしない。 */
export function isSafeUrl(url: string): boolean {
  try {
    const { protocol } = new URL(url)
    return protocol === 'https:' || protocol === 'http:'
  } catch {
    return false
  }
}
