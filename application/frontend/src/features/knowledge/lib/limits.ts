/** backend の入力の上限(docs/application/backend/data-model.md)。最終的な検査は backend が行う。 */
export const LIMITS = {
  title: 200,
  kind: 50,
  summary: 1000,
  body: 20000,
  url: 2048,
  location: 200,
  tag: 50,
  tags: 20,
  references: 50,
  relatedNotes: 50,
  batchItems: 100,
  batchBytes: 1024 * 1024,
} as const

/** 一覧を 1 回に取得する件数。backend の既定と同じ。 */
export const PAGE_SIZE = 20
