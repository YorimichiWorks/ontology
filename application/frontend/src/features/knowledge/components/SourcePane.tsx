import { Pencil } from 'lucide-react'
import { useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { Button } from '@/shared/ui/button'
import { Loading } from '@/shared/ui'
import { useSource } from '../hooks/use-details'
import { formatDateTime, toErrorMessage } from '../lib/format'
import { detailPath, isSafeUrl } from '../lib/paths'
import type { SourceDetail } from '../types'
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

  if (editing) {
    return <SourceForm source={source} onDone={() => setEditing(false)} />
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
        <Button variant="outline" onClick={() => setEditing(true)}>
          <Pencil />
          編集
        </Button>
      </header>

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
