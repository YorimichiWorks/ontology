/** 画面で扱う種別。URL の `/knowledge/<種別>` と対応する。 */
export type KnowledgeType = 'notes' | 'sources' | 'tags'

/** 一覧に載せるノートまたは資料。本文は持たない。 */
export interface Summary {
  id: string
  title: string
  kind: string
  updated_at: string | null
}

export interface TagCount {
  name: string
  note_count: number
}

export interface LinkedItem {
  id: string
  title: string
}

export interface ReferenceItem {
  source_id: string
  title: string
  location: string | null
}

export interface NoteDetail {
  id: string
  title: string
  kind: string
  body: string
  updated_at: string | null
  references: ReferenceItem[]
  tags: string[]
  related_notes: LinkedItem[]
}

export interface SourceDetail {
  id: string
  title: string
  kind: string
  url: string | null
  summary: string | null
  updated_at: string | null
  referenced_by: LinkedItem[]
}

export interface SearchResult {
  type: 'note' | 'source' | 'tag'
  /** タグは名前。 */
  id: string
  title: string
  kind: string | null
}

export interface SearchResponse {
  results: SearchResult[]
  truncated: boolean
}

/** ノートの追加と更新。更新では、リレーションは種類ごとに一覧全体で置き換わる。 */
export interface NoteInput {
  title: string
  kind: string
  body: string
  references: { source_id: string; location: string | null }[]
  tags: string[]
  related_notes: string[]
}

/** 資料の追加と更新。url と summary の空文字列は、未設定(更新では削除)になる。 */
export interface SourceInput {
  title: string
  kind: string
  url: string
  summary: string
}

/** 一覧の 1 行。ノート、資料、タグ、検索結果を同じ形で扱う。 */
export interface Entry {
  type: 'note' | 'source' | 'tag'
  id: string
  title: string
  /** kind、件数、更新日など、タイトルの下に出す補足。 */
  detail: string
}

/** 一括作成の 1 件。画面で使う項目以外は、backend がそのまま検査する。 */
export interface BatchItem {
  title: string
  [field: string]: unknown
}

export interface BatchInput {
  sources?: BatchItem[]
  notes?: BatchItem[]
}

export interface CreatedItem {
  id: string
  title: string
  key: string | null
}

export interface BatchResult {
  sources: CreatedItem[]
  notes: CreatedItem[]
}
