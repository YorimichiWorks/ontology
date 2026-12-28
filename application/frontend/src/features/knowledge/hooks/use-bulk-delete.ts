import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ApiError, useApiClient } from '@/api'
import type { HttpClient } from '@/api'
import { deleteNote, deleteSource, deleteTag } from '../api/knowledge-api'
import { toErrorMessage } from '../lib/format'
import type { Entry } from '../types'

export interface BulkDeleteResult {
  deleted: Entry[]
  /** 使用中(409)で残した項目。force を付けると削除できる。 */
  inUse: Entry[]
  failed: { entry: Entry; message: string }[]
}

function remove(client: HttpClient, entry: Entry, force: boolean): Promise<void> {
  switch (entry.type) {
    case 'note':
      return deleteNote(client, entry.id)
    case 'source':
      return deleteSource(client, entry.id, force)
    case 'tag':
      return deleteTag(client, entry.id, force)
  }
}

/**
 * 1 件ずつ順に削除する。途中で失敗しても残りを続け、結果を分けて返す。
 * すでに削除されていた項目(404)は、削除できたものとする。
 */
export function useBulkDelete() {
  const client = useApiClient()
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({ entries, force }: { entries: Entry[]; force: boolean }) => {
      const result: BulkDeleteResult = { deleted: [], inUse: [], failed: [] }
      for (const entry of entries) {
        try {
          await remove(client, entry, force)
          result.deleted.push(entry)
        } catch (error) {
          const status = error instanceof ApiError ? error.status : undefined
          if (status === 404) {
            result.deleted.push(entry)
          } else if (status === 409 && !force && entry.type !== 'note') {
            result.inUse.push(entry)
          } else {
            result.failed.push({ entry, message: toErrorMessage(error) })
          }
        }
      }
      return result
    },
    // 削除した項目の詳細は取り直さない。表示中に取り直すと 404 になるため。
    onSuccess: ({ deleted }) => {
      const gone = new Set(deleted.map((entry) => JSON.stringify([entry.type, entry.id])))
      return queryClient.invalidateQueries({
        queryKey: ['knowledge'],
        predicate: ({ queryKey }) => !gone.has(JSON.stringify([queryKey[1], queryKey[2]])),
      })
    },
  })
}
