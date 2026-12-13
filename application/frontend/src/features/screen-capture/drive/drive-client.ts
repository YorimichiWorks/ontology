export interface DriveFolder {
  id: string
  name: string
}

export interface DriveFile {
  name: string
  blob: Blob
}

/** Google Drive への保存。画面は、実装が Google かモックかを知らない。 */
export interface DriveClient {
  /** ログイン中のアカウント。選んだ保存先をアカウントごとに覚えるために使う。 */
  account: string
  /** ボタンを押した直後に同意画面を開けるよう、事前に準備する。 */
  prepare(): Promise<void>
  /** 保存先のフォルダを利用者に選んでもらう。取り消した場合は null。 */
  pickFolder(): Promise<DriveFolder | null>
  /**
   * parentId の中にフォルダを作り、files を保存する。保存が終わる順は決まっていない。
   * 1件保存するたびに、保存できた件数を渡して onProgress を呼ぶ。戻り値は作ったフォルダの URL。
   */
  saveFiles(
    parentId: string,
    folderName: string,
    files: DriveFile[],
    onProgress: (saved: number) => void,
  ): Promise<string>
}
