import { Pencil } from 'lucide-react'
import { useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { Button } from '@/shared/ui/button'
import { Loading } from '@/shared/ui'
import { useNote } from '../hooks/use-details'
import { formatDateTime, toErrorMessage } from '../lib/format'
import { detailPath } from '../lib/paths'
import type { NoteDetail } from '../types'
import { ErrorMessage } from './ErrorMessage'
import { NoteForm } from './NoteForm'

export function NotePane({ id }: { id: string }) {
  const query = useNote(id)
  if (query.isPending) {
    return <Loading />
  }
  if (query.error !== null) {
    return <ErrorMessage message={toErrorMessage(query.error)} />
  }
  // id が変わったら編集を終える。
  return <NoteBody key={id} note={query.data} />
}

function NoteBody({ note }: { note: NoteDetail }) {
  const [editing, setEditing] = useState(false)
  const { search } = useLocation()

  if (editing) {
    return <NoteForm note={note} onDone={() => setEditing(false)} />
  }
  return (
    <article className="space-y-6">
      <header className="flex items-start justify-between gap-4">
        <div className="min-w-0 space-y-1">
          <h2 className="break-words text-xl font-semibold">{note.title}</h2>
          <p className="text-sm text-muted-foreground">
            {note.kind} ・ 更新 {formatDateTime(note.updated_at)}
          </p>
        </div>
        <Button variant="outline" onClick={() => setEditing(true)}>
          <Pencil />
          編集
        </Button>
      </header>

      <p className="whitespace-pre-wrap break-words text-sm leading-7">{note.body}</p>

      <section className="space-y-2" aria-label="タグ">
        <h3 className="text-sm font-medium">タグ</h3>
        {note.tags.length === 0 ? (
          <p className="text-sm text-muted-foreground">なし</p>
        ) : (
          <ul className="flex flex-wrap gap-1.5">
            {note.tags.map((tag) => (
              <li key={tag}>
                <Link
                  to={detailPath('tag', tag, search)}
                  className="inline-flex rounded-full border bg-secondary px-2.5 py-0.5 text-xs hover:bg-accent"
                >
                  {tag}
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="space-y-2" aria-label="参照する資料">
        <h3 className="text-sm font-medium">参照する資料</h3>
        {note.references.length === 0 ? (
          <p className="text-sm text-muted-foreground">なし</p>
        ) : (
          <ul className="space-y-1 text-sm">
            {note.references.map((reference) => (
              <li key={reference.source_id}>
                <Link
                  to={detailPath('source', reference.source_id, search)}
                  className="text-primary underline-offset-4 hover:underline"
                >
                  {reference.title}
                </Link>
                {reference.location !== null && (
                  <span className="ml-2 text-muted-foreground">{reference.location}</span>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="space-y-2" aria-label="関連ノート">
        <h3 className="text-sm font-medium">関連ノート</h3>
        {note.related_notes.length === 0 ? (
          <p className="text-sm text-muted-foreground">なし</p>
        ) : (
          <ul className="space-y-1 text-sm">
            {note.related_notes.map((related) => (
              <li key={related.id}>
                <Link
                  to={detailPath('note', related.id, search)}
                  className="text-primary underline-offset-4 hover:underline"
                >
                  {related.title}
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>
    </article>
  )
}
