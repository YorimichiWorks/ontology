export type ItemStatus = 'waiting' | 'processing' | 'done' | 'failed'

/** 一覧の 1 枚。順序は一覧の並びで決まる。 */
export interface ImageItem {
  /** 「ファイル名、サイズ、更新日時」から作る。保存済みの結果のキーにも使う。 */
  id: string
  file: File
  status: ItemStatus
  /** 認識した本文。status が done のときだけある。 */
  text?: string
  /** 失敗の理由。status が failed のときだけある。 */
  error?: string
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
