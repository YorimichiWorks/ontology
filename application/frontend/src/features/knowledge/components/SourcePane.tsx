import { Pencil, Trash2 } from 'lucide-react'
import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { Button } from '@/shared/ui/button'
import { Loading } from '@/shared/ui'
import { useDeleteSource, useSource } from '../hooks/use-details'
import { formatDateTime, toErrorMessage } from '../lib/format'
import { detailPath, isSafeUrl, listPath } from '../lib/paths'
import type { SourceDetail } from '../types'
import { DeleteConfirm } from './DeleteConfirm'
import { ErrorMessage } from './ErrorMessage'
import { SourceForm } from './SourceForm'

export function SourcePane({ id }: { id: string }) {
  const query = useSource(id)
  if (query.isPending) {
    return <Loading />
  }
  if (query.error !== null) {
    return <ErrorMessage message={toErrorMessage(query.error)} />
  }
  return <SourceBody key={id} source={query.data} />
}

function SourceBody({ source }: { source: SourceDetail }) {
  const [editing, setEditing] = useState(false)
  const { search } = useLocation()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const remove = useDeleteSource(source.id)
  const [confirming, setConfirming] = useState(false)

  async function leave() {
    await navigate(listPath('sources', search), { flushSync: true })
    queryClient.removeQueries({ queryKey: ['knowledge', 'source', source.id] })
  }

  if (editing) {
    return (
      <SourceForm
        source={source}
        onSaved={() => setEditing(false)}
        onCancel={() => setEditing(false)}
      />
    )
  }
  return (
    <article className="space-y-6">
      <header className="flex items-start justify-between gap-4">
        <div className="min-w-0 space-y-1">
          <h2 className="break-words text-xl font-semibold">{source.title}</h2>
          <p className="text-sm text-muted-foreground">
            {source.kind} ・ 更新 {formatDateTime(source.updated_at)}
          </p>
        </div>
        <div className="flex shrink-0 gap-2">
          <Button variant="outline" onClick={() => setEditing(true)}>
            <Pencil />
            編集
          </Button>
          {!confirming && (
            <Button variant="outline" onClick={() => setConfirming(true)}>
              <Trash2 />
              削除
            </Button>
          )}
        </div>
      </header>

      {confirming && (
        <DeleteConfirm
          label="資料の削除の確認"
          question={`資料「${source.title}」を削除しますか? 元に戻せません。`}
          inUseNote="削除すると、参照しているノートからこの資料への参照が外れます。"
          pending={remove.isPending}
          error={remove.error}
          onConfirm={(force) => remove.mutate(force, { onSuccess: leave })}
          onCancel={() => {
            remove.reset()
            setConfirming(false)
          }}
        />
      )}

      {source.url !== null &&
        (isSafeUrl(source.url) ? (
          <a
            href={source.url}
            target="_blank"
            rel="noreferrer noopener"
            className="block break-all text-sm text-primary underline-offset-4 hover:underline"
          >
            {source.url}
          </a>
        ) : (
          <p className="break-all text-sm">{source.url}</p>
        ))}

      {source.summary !== null && (
        <p className="whitespace-pre-wrap break-words text-sm leading-7">{source.summary}</p>
      )}

      <section className="space-y-2" aria-label="この資料を参照するノート">
        <h3 className="text-sm font-medium">この資料を参照するノート</h3>
        {source.referenced_by.length === 0 ? (
          <p className="text-sm text-muted-foreground">なし</p>
        ) : (
          <ul className="space-y-1 text-sm">
            {source.referenced_by.map((note) => (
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
      </section>
    </article>
  )
}
