import { useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { useApiClient } from '@/api'
import { listNotes, listSources, listTags, searchKnowledge } from '../api/knowledge-api'
import { PAGE_SIZE } from '../lib/limits'
import { formatDate, toErrorMessage } from '../lib/format'
import type { Entry, KnowledgeType, Summary } from '../types'

export interface EntriesQuery {
  type: KnowledgeType
  /** 空でなければ検索。このとき tag と kind は使わない。 */
  q: string
  tag: string
  kind: string
}

const SEARCH_TYPE = { notes: 'note', sources: 'source', tags: 'tag' } as const

const toEntry = (type: 'note' | 'source') => (item: Summary) => ({
  type,
  id: item.id,
  title: item.title,
  detail: `${item.kind} ・ ${formatDate(item.updated_at)}`,
})

/** 種別と条件に応じた一覧。検索語があれば検索、なければ更新日時順の一覧にする。 */
export function useEntries({ type, q, tag, kind }: EntriesQuery) {
  const client = useApiClient()
  const keyword = q.trim()
  const searching = keyword !== ''

  const search = useQuery({
    queryKey: ['knowledge', 'search', keyword],
    queryFn: () => searchKnowledge(client, keyword),
    enabled: searching,
    retry: false,
  })
  const notes = useInfiniteQuery({
    queryKey: ['knowledge', 'notes', { tag, kind }],
    queryFn: ({ pageParam }) =>
      listNotes(client, { tag, kind, limit: PAGE_SIZE, offset: pageParam }),
    initialPageParam: 0,
    getNextPageParam: (last, all) => (last.length < PAGE_SIZE ? undefined : all.length * PAGE_SIZE),
    enabled: !searching && type === 'notes',
    retry: false,
  })
  const sources = useInfiniteQuery({
    queryKey: ['knowledge', 'sources', { kind }],
    queryFn: ({ pageParam }) => listSources(client, { kind, limit: PAGE_SIZE, offset: pageParam }),
    initialPageParam: 0,
    getNextPageParam: (last, all) => (last.length < PAGE_SIZE ? undefined : all.length * PAGE_SIZE),
    enabled: !searching && type === 'sources',
    retry: false,
  })
  const tags = useQuery({
    queryKey: ['knowledge', 'tags'],
    queryFn: () => listTags(client),
    enabled: !searching && type === 'tags',
    retry: false,
  })

  if (searching) {
    const wanted = SEARCH_TYPE[type]
    const entries: Entry[] = (search.data?.results ?? [])
      .filter((result) => result.type === wanted)
      .map((result) => ({
        type: result.type,
        id: result.id,
        title: result.title,
        detail: result.kind ?? '',
      }))
    return {
      entries,
      loading: search.isPending,
      errorMessage: search.error === null ? null : toErrorMessage(search.error),
      truncated: search.data?.truncated ?? false,
      hasMore: false,
      loadMore: () => undefined,
      loadingMore: false,
    }
  }

  if (type === 'tags') {
    return {
      entries: (tags.data ?? []).map((item): Entry => ({
        type: 'tag',
        id: item.name,
        title: item.name,
        detail: `${item.note_count} 件`,
      })),
      loading: tags.isPending,
      errorMessage: tags.error === null ? null : toErrorMessage(tags.error),
      truncated: false,
      hasMore: false,
      loadMore: () => undefined,
      loadingMore: false,
    }
  }

  const list = type === 'notes' ? notes : sources
  const itemType = type === 'notes' ? 'note' : 'source'
  return {
    entries: (list.data?.pages ?? []).flat().map(toEntry(itemType)),
    loading: list.isPending,
    errorMessage: list.error === null ? null : toErrorMessage(list.error),
    truncated: false,
    hasMore: list.hasNextPage,
    loadMore: () => void list.fetchNextPage(),
    loadingMore: list.isFetchingNextPage,
  }
}

/** タグの一覧。絞り込みの選択肢と、タグの入力の補完に使う。 */
export function useTags() {
  const client = useApiClient()
  return useQuery({ queryKey: ['knowledge', 'tags'], queryFn: () => listTags(client) })
}

/** 検索語に一致する起点ノード。リンクの選択に使う。空なら検索しない。 */
export function useSearchResults(q: string) {
  const client = useApiClient()
  const keyword = q.trim()
  return useQuery({
    queryKey: ['knowledge', 'search', keyword],
    queryFn: () => searchKnowledge(client, keyword),
    enabled: keyword !== '',
    retry: false,
  })
}
