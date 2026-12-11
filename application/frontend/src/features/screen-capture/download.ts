/** ブラウザのダウンロードとして保存する。 */
export function downloadBlob(blob: Blob, fileName: string): void {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = fileName
  link.click()
  // クリック直後に解放するとダウンロードが始まらないブラウザがあるため、少し待つ。
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
