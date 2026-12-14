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

type SavePicker = (options: {
  suggestedName: string
  types: { description: string; accept: Record<string, string[]> }[]
  excludeAcceptAllOption: boolean
}) => Promise<FileSystemFileHandle>

type WriteText = (text: string) => Promise<void> | void

/** ユーザー操作が有効なうちに、本文整形の通信より先に呼ぶ。 */
export async function chooseDestination(format: TranscriptFormat): Promise<WriteText | null> {
  const browser = window as Window & { showSaveFilePicker?: SavePicker }
  const suggestedName = transcriptFileName(format)
  const extension = '.' + EXTENSIONS[format]
  if (typeof browser.showSaveFilePicker !== 'function') {
    const name = window
      .prompt(
        'ファイル名を入力してください。保存場所はブラウザのダウンロード設定に従います。',
        suggestedName,
      )
      ?.trim()
    if (!name) return null
    const fileName = name.replace(/\.(txt|md)$/i, '') + extension
    return (text) => downloadText(text, fileName)
  }

  const markdown = format === 'markdown'
  const mime = markdown ? 'text/markdown' : 'text/plain'
  let handle: FileSystemFileHandle
  try {
    handle = await browser.showSaveFilePicker({
      suggestedName,
      types: [{ description: markdown ? 'Markdown' : 'テキスト', accept: { [mime]: [extension] } }],
      excludeAcceptAllOption: true,
    })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') return null
    throw error
  }

  return async (text) => {
    const stream = await handle.createWritable()
    await stream.write(text)
    await stream.close()
  }
}
