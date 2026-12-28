import { Link, useLocation } from 'react-router-dom'
import { Button } from '@/shared/ui/button'
import { Loading } from '@/shared/ui'
import { cn } from '@/shared/lib/utils'
import { detailPath } from '../lib/paths'
import type { Entry } from '../types'
import { ErrorMessage } from './ErrorMessage'

export function EntryList({
  entries,
  selectedId,
  loading,
  errorMessage,
  truncated,
  hasMore,
  loadingMore,
  onLoadMore,
  checkedIds,
  onToggle,
  locked,
}: {
  entries: Entry[]
  selectedId: string | undefined
  loading: boolean
  errorMessage: string | null
  truncated: boolean
  hasMore: boolean
  loadingMore: boolean
  onLoadMore: () => void
  /** まとめて削除の対象に選んだ項目の ID。 */
  checkedIds: ReadonlySet<string>
  onToggle: (id: string) => void
  locked: boolean
}) {
  const { search } = useLocation()

  if (loading) {
    return <Loading />
  }
  if (errorMessage !== null) {
    return <ErrorMessage message={errorMessage} />
  }
  if (entries.length === 0) {
    return (
      <p className="p-4 text-center text-sm text-muted-foreground">該当するものはありません。</p>
    )
  }
  return (
    <div className="space-y-3">
      <ul className="divide-y rounded-xl border bg-card" aria-label="一覧">
        {entries.map((entry) => (
          <li key={`${entry.type}:${entry.id}`} className="flex">
            <label className="flex items-center pl-4">
              <input
                type="checkbox"
                className="size-4 accent-primary"
                aria-label={`「${entry.title}」を選択`}
                checked={checkedIds.has(entry.id)}
                disabled={locked}
                onChange={() => onToggle(entry.id)}
              />
            </label>
            <Link
              to={detailPath(entry.type, entry.id, search)}
              aria-current={entry.id === selectedId ? 'true' : undefined}
              className={cn(
                'block min-w-0 flex-1 px-3 py-3 text-sm outline-none hover:bg-accent focus-visible:bg-accent',
                entry.id === selectedId && 'bg-accent',
              )}
            >
              <span className="block truncate font-medium">{entry.title}</span>
              {entry.detail !== '' && (
                <span className="block truncate text-xs text-muted-foreground">{entry.detail}</span>
              )}
            </Link>
          </li>
        ))}
      </ul>
      {truncated && (
        <p className="text-xs text-muted-foreground">
          結果が多いため、上位のみ表示しています。検索語を絞り込んでください。
        </p>
      )}
      {hasMore && (
        <Button variant="outline" size="sm" onClick={onLoadMore} disabled={loadingMore}>
          {loadingMore ? '読み込み中…' : 'さらに読み込む'}
        </Button>
      )}
    </div>
  )
}
