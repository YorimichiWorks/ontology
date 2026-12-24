import type { HttpClient } from '@/api'

export const key = 'ontology.revision'
export const defaultInstruction = '不要な相槌や重複表現を削除し、読みやすい文章に整えてください。'
type Version = { text: string; label: string }
export type DocumentState = {
  name: string
  versions: Version[]
  draft: string
  base: number
  instruction: string
}

export function load(): DocumentState | null {
  try {
    return JSON.parse(sessionStorage.getItem(key) ?? 'null')
  } catch {
    return null
  }
}

export function append(doc: DocumentState, text: string, label: string): DocumentState {
  return {
    ...doc,
    draft: text,
    base: doc.versions.length - 1,
    versions: [...doc.versions, { text, label }],
  }
}

export function save(doc: DocumentState) {
  return doc.versions.at(-1)?.text === doc.draft ? doc : append(doc, doc.draft, '手動編集')
}

export async function readFile(file: File) {
  const bytes = await file.arrayBuffer()
  let text: string
  try {
    text = new TextDecoder('utf-8', { fatal: true }).decode(bytes)
  } catch {
    text = new TextDecoder('shift_jis', { fatal: true }).decode(bytes)
  }
  if (!text.trim() || text.includes('\0')) throw new Error()
  return text.replace(/\r\n?/g, '\n')
}

// 分割位置の改行・空白はモデルに任せず元のままつなぐ。
export async function revise(client: HttpClient, doc: DocumentState, signal: AbortSignal) {
  let rest = doc.draft
  let output = ''
  while (rest) {
    signal.throwIfAborted()
    let end = rest.length
    if (end > 8000) {
      const prefix = rest.slice(0, 8000)
      end = prefix.lastIndexOf('\n') + 1 || prefix.lastIndexOf('。') + 1 || 8000
      if (/[\uD800-\uDBFF]/.test(rest.charAt(end - 1))) end--
    }
    const chunk = rest.slice(0, end)
    rest = rest.slice(end)
    const text = chunk.trim()
    if (!text) {
      output += chunk
      continue
    }
    const result = await client.post<{ text: string }>(
      '/api/v1/revisions',
      { text, instruction: doc.instruction },
      signal,
    )
    if (typeof result.text !== 'string' || !result.text.trim()) throw new Error()
    output += chunk.replace(text, () => result.text.trim())
  }
  return output
}
