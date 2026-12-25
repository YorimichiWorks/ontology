import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useApiClient } from '@/api'
import {
  createNote,
  createSource,
  deleteNote,
  deleteSource,
  deleteTag,
  getNote,
  getSource,
  importKnowledge,
  listNotes,
  updateNote,
  updateSource,
} from '../api/knowledge-api'
import { PAGE_SIZE } from '../lib/limits'
import type { BatchInput, NoteInput, SourceInput } from '../types'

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

/** id がなければ追加、あれば更新する。保存後は、詳細・一覧・検索・タグの件数を取り直す。 */
export function useSaveNote(id: string | undefined) {
  const client = useApiClient()
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (input: NoteInput): Promise<{ id: string }> =>
      id === undefined ? createNote(client, input) : updateNote(client, id, input),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['knowledge'] }),
  })
}

export function useSaveSource(id: string | undefined) {
  const client = useApiClient()
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (input: SourceInput): Promise<{ id: string }> =>
      id === undefined ? createSource(client, input) : updateSource(client, id, input),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['knowledge'] }),
  })
}

export function useImportKnowledge() {
  const client = useApiClient()
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (input: BatchInput) => importKnowledge(client, input),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['knowledge'] }),
  })
}

/**
 * 削除した項目の詳細は取り直さない。表示中に取り直すと 404 になり、
 * 詳細が閉じて、一覧へ戻る処理が呼ばれなくなるため。
 */
function useInvalidateExcept(type: 'note' | 'source', id: string) {
  const queryClient = useQueryClient()
  return () =>
    queryClient.invalidateQueries({
      queryKey: ['knowledge'],
      predicate: ({ queryKey }) => !(queryKey[1] === type && queryKey[2] === id),
    })
}

export function useDeleteNote(id: string) {
  const client = useApiClient()
  return useMutation({
    mutationFn: () => deleteNote(client, id),
    onSuccess: useInvalidateExcept('note', id),
  })
}

export function useDeleteSource(id: string) {
  const client = useApiClient()
  return useMutation({
    mutationFn: (force: boolean) => deleteSource(client, id, force),
    onSuccess: useInvalidateExcept('source', id),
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
