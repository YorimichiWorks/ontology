export type ItemStatus = 'waiting' | 'processing' | 'done' | 'failed'

/** 一覧の 1 枚。順序は一覧の並びで決まる。 */
export interface ImageItem {
  /** 「ファイル名、サイズ、更新日時」(PDF はさらにページ番号)から作る。一覧内の重複判定専用。 */
  id: string
  /** 元の PDF の ID。PDF から変換したページだけにある。 */
  sourceId?: string
  /** 送る画像。PDF のページは、変換後の画像。 */
  file: File
  status: ItemStatus
  /** 認識した本文。status が done のときだけある。 */
  text?: string
  /** 失敗の理由。status が failed のときだけある。 */
  error?: string
}

/** PDF の変換の進み具合。 */
export interface ConversionProgress {
  name: string
  page: number
  pageCount: number
}

export interface RejectedFile {
  name: string
  reason: string
}

/** 保存する本文の形式。 */
export type TranscriptFormat = 'text' | 'markdown'

export interface PageInput {
  text: string
  failed: boolean
}
