import { useQuery } from '@tanstack/react-query'
import { ApiError, useApiClient } from '@/api'
import { runInspection } from '../api/inspection-api'

const FETCH_FAILED = '通信に失敗しました。接続を確認してください。'

/**
 * 検査の結果。自動では実行せず、`run` を呼んだときだけ全件を読む。
 * 結果はキャッシュに残るため、別の画面から戻っても再実行しない。
 */
export function useInspection() {
  const client = useApiClient()
  const query = useQuery({
    queryKey: ['inspection'],
    queryFn: () => runInspection(client),
    enabled: false,
    retry: false,
    staleTime: Infinity,
  })
  let errorMessage: string | null = null
  if (query.error !== null) {
    errorMessage = query.error instanceof ApiError ? query.error.message : FETCH_FAILED
  }
  return {
    result: query.data ?? null,
    running: query.isFetching,
    errorMessage,
    run: () => void query.refetch(),
  }
}
