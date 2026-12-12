import type { TranscriptFormat } from '../types'

const EXTENSIONS: Record<TranscriptFormat, string> = { text: 'txt', markdown: 'md' }

/** 日付つきのファイル名(例: transcript-2026-12-12.txt)。ローカルの日付を使う。 */
export function transcriptFileName(format: TranscriptFormat, now: Date = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, '0')
  const date = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`
  return `transcript-${date}.${EXTENSIONS[format]}`
}

/** 本文を UTF-8 のファイルとして保存させる。MIME タイプは拡張子で決める。 */
export function downloadText(text: string, fileName: string): void {
  const type = fileName.endsWith('.md') ? 'text/markdown' : 'text/plain'
  const url = URL.createObjectURL(new Blob([text], { type: `${type};charset=utf-8` }))
  const link = document.createElement('a')
  link.href = url
  link.download = fileName
  document.body.append(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}
