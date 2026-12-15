import { LoaderCircle, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { ApiError } from '@/api'
import { Button } from '@/shared/ui/button'
import { Loading } from '@/shared/ui'
import { useDeleteTag, useTaggedNotes } from '../hooks/use-details'
import { toErrorMessage } from '../lib/format'
import { detailPath, listPath } from '../lib/paths'
import { ErrorMessage } from './ErrorMessage'

/** タグの詳細。付いているノートの一覧と、削除を出す。タグ自体は名前だけで、編集しない。 */
export function TagPane({ name }: { name: string }) {
  const { search } = useLocation()
  const navigate = useNavigate()
  const tagged = useTaggedNotes(name)
  const remove = useDeleteTag(name)
  const [confirming, setConfirming] = useState(false)
  // 使用中で削除できなかったとき、ノートからタグが外れることを確認してもらう。
  const inUseMessage =
    remove.error instanceof ApiError && remove.error.status === 409 ? remove.error.message : null
  const inUse = inUseMessage !== null

  function run(force: boolean) {
    remove.mutate(force, { onSuccess: () => navigate(listPath('tags', search)) })
  }

  return (
    <article className="space-y-6">
      <header className="flex items-start justify-between gap-4">
        <h2 className="break-words text-xl font-semibold">{name}</h2>
        {!confirming && (
          <Button variant="outline" onClick={() => setConfirming(true)}>
            <Trash2 />
            削除
          </Button>
        )}
      </header>

      {confirming && (
        <div
          role="group"
          aria-label="タグの削除の確認"
          className="space-y-3 rounded-xl border border-destructive/40 p-4"
        >
          <p className="text-sm">
            {inUse
              ? `${inUseMessage} 削除すると、付いているノートからこのタグが外れます。`
              : `タグ「${name}」を削除しますか?`}
          </p>
          {remove.error !== null && !inUse && (
            <ErrorMessage message={toErrorMessage(remove.error)} />
          )}
          <div className="flex gap-2">
            <Button variant="destructive" disabled={remove.isPending} onClick={() => run(inUse)}>
              {remove.isPending && <LoaderCircle className="animate-spin" />}
              {inUse ? 'ノートから外して削除' : '削除する'}
            </Button>
            <Button
              variant="outline"
              disabled={remove.isPending}
              onClick={() => {
                remove.reset()
                setConfirming(false)
              }}
            >
              キャンセル
            </Button>
          </div>
        </div>
      )}

      <section className="space-y-2" aria-label="このタグが付いたノート">
        <h3 className="text-sm font-medium">このタグが付いたノート</h3>
        {tagged.isPending ? (
          <Loading />
        ) : tagged.error !== null ? (
          <ErrorMessage message={toErrorMessage(tagged.error)} />
        ) : tagged.notes.length === 0 ? (
          <p className="text-sm text-muted-foreground">なし</p>
        ) : (
          <ul className="space-y-1 text-sm">
            {tagged.notes.map((note) => (
              <li key={note.id}>
                <Link
                  to={detailPath('note', note.id, search)}
                  className="text-primary underline-offset-4 hover:underline"
                >
                  {note.title}
                </Link>
              </li>
            ))}
          </ul>
        )}
        {tagged.hasNextPage && (
          <Button
            variant="outline"
            size="sm"
            disabled={tagged.isFetchingNextPage}
            onClick={() => void tagged.fetchNextPage()}
          >
            さらに読み込む
          </Button>
        )}
      </section>
    </article>
  )
}
