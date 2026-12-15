import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useApiClient } from '@/api'
import {
  deleteTag,
  getNote,
  getSource,
  listNotes,
  updateNote,
  updateSource,
} from '../api/knowledge-api'
import { PAGE_SIZE } from '../lib/limits'
import type { NoteUpdate, SourceUpdate } from '../types'

export function useNote(id: string) {
  const client = useApiClient()
  return useQuery({
    queryKey: ['knowledge', 'note', id],
    queryFn: () => getNote(client, id),
    retry: false,
  })
}

export function useSource(id: string) {
  const client = useApiClient()
  return useQuery({
    queryKey: ['knowledge', 'source', id],
    queryFn: () => getSource(client, id),
    retry: false,
  })
}

/** 1 つのタグが付いたノート。 */
export function useTaggedNotes(tag: string) {
  const client = useApiClient()
  const query = useInfiniteQuery({
    queryKey: ['knowledge', 'notes', { tag, kind: '' }],
    queryFn: ({ pageParam }) => listNotes(client, { tag, limit: PAGE_SIZE, offset: pageParam }),
    initialPageParam: 0,
    getNextPageParam: (last, all) => (last.length < PAGE_SIZE ? undefined : all.length * PAGE_SIZE),
    retry: false,
  })
  return { ...query, notes: (query.data?.pages ?? []).flat() }
}

/** 更新後は、詳細・一覧・検索・タグの件数を取り直す。 */
export function useUpdateNote(id: string) {
  const client = useApiClient()
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (input: NoteUpdate) => updateNote(client, id, input),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['knowledge'] }),
  })
}

export function useUpdateSource(id: string) {
  const client = useApiClient()
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (input: SourceUpdate) => updateSource(client, id, input),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['knowledge'] }),
  })
}

export function useDeleteTag(name: string) {
  const client = useApiClient()
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (force: boolean) => deleteTag(client, name, force),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['knowledge'] }),
  })
}
