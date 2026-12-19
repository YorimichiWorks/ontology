/** 差分の比較に使う、縮小した白黒の画像。`data` は1画素1バイトの明るさ(0〜255)。 */
export interface Thumbnail {
  width: number
  height: number
  data: Uint8Array
}

/** 共有中の画面から取り出した1フレーム。使い終わったら `close()` で解放する。 */
export interface CaptureFrame {
  thumbnail: Thumbnail
  /** 元の解像度の PNG にする。`close()` より前に呼ぶ。 */
  toPng(): Promise<Blob>
  close(): void
}

/** 画面共有の1回分。開始から停止まで。 */
export interface CaptureSession {
  /** プレビューに映す映像。テスト用の実装では持たない。 */
  stream: MediaStream | null
  grab(): Promise<CaptureFrame>
  advance?(): Promise<void>
  stop(): void
  /** ブラウザ側で共有を止めたときに呼ばれる。 */
  onEnded(listener: () => void): void
}

/** 撮影した画像。`url` はサムネイルの表示用で、削除するときに解放する。 */
export interface CapturedImage {
  id: number
  blob: Blob
  url: string
  thumbnail: Thumbnail
}
