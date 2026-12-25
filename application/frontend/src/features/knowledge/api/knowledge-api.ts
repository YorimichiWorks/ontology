import type { HttpClient } from '@/api'
import type {
  BatchInput,
  BatchResult,
  NoteDetail,
  NoteInput,
  SearchResponse,
  SourceDetail,
  SourceInput,
  Summary,
  TagCount,
} from '../types'

function withQuery(path: string, params: Record<string, string | number | undefined>): string {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== '') {
      query.set(key, String(value))
    }
  }
  const text = query.toString()
  return text === '' ? path : `${path}?${text}`
}

const segment = encodeURIComponent

export interface NoteQuery {
  tag?: string
  kind?: string
  limit: number
  offset: number
}

export interface SourceQuery {
  kind?: string
  limit: number
  offset: number
}

export async function listNotes(client: HttpClient, query: NoteQuery): Promise<Summary[]> {
  const data = await client.get<{ notes: Summary[] }>(withQuery('/api/v1/notes', { ...query }))
  return data.notes
}

export async function listSources(client: HttpClient, query: SourceQuery): Promise<Summary[]> {
  const data = await client.get<{ sources: Summary[] }>(withQuery('/api/v1/sources', { ...query }))
  return data.sources
}

export async function listTags(client: HttpClient): Promise<TagCount[]> {
  const data = await client.get<{ tags: TagCount[] }>('/api/v1/tags')
  return data.tags
}

export function getNote(client: HttpClient, id: string): Promise<NoteDetail> {
  return client.get(`/api/v1/notes/${segment(id)}`)
}

export function getSource(client: HttpClient, id: string): Promise<SourceDetail> {
  return client.get(`/api/v1/sources/${segment(id)}`)
}

export function updateNote(client: HttpClient, id: string, input: NoteInput): Promise<NoteDetail> {
  return client.patch(`/api/v1/notes/${segment(id)}`, input)
}

export function updateSource(
  client: HttpClient,
  id: string,
  input: SourceInput,
): Promise<SourceDetail> {
  return client.patch(`/api/v1/sources/${segment(id)}`, input)
}

export function createNote(client: HttpClient, input: NoteInput): Promise<{ id: string }> {
  return client.post('/api/v1/notes', input)
}

export function createSource(client: HttpClient, input: SourceInput): Promise<{ id: string }> {
  return client.post('/api/v1/sources', input)
}

/** 資料とノートをまとめて追加する。1 件でも問題があれば、何も追加されない。 */
export function importKnowledge(client: HttpClient, input: BatchInput): Promise<BatchResult> {
  return client.post('/api/v1/imports', input)
}

export function deleteNote(client: HttpClient, id: string): Promise<void> {
  return client.delete(`/api/v1/notes/${segment(id)}`)
}

/** `force` を付けないと、ノートから参照されている資料は削除されない(409)。 */
export function deleteSource(client: HttpClient, id: string, force: boolean): Promise<void> {
  return client.delete(withQuery(`/api/v1/sources/${segment(id)}`, { force: force ? 'true' : '' }))
}

/** `force` を付けないと、ノートに付いているタグは削除されない(409)。 */
export function deleteTag(client: HttpClient, name: string, force: boolean): Promise<void> {
  return client.delete(withQuery(`/api/v1/tags/${segment(name)}`, { force: force ? 'true' : '' }))
}

export function searchKnowledge(client: HttpClient, q: string): Promise<SearchResponse> {
  return client.get(withQuery('/api/v1/search', { q }))
}
