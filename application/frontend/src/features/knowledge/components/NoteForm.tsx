import { LoaderCircle, X } from 'lucide-react'
import { useId, useState } from 'react'
import type { FormEvent } from 'react'
import { Button } from '@/shared/ui/button'
import { Input, Textarea } from '@/shared/ui/input'
import { useSaveNote } from '../hooks/use-details'
import { toErrorMessage } from '../lib/format'
import { LIMITS } from '../lib/limits'
import type { NoteDetail } from '../types'
import { ErrorMessage } from './ErrorMessage'
import { FormField } from './FormField'
import { LinkPicker } from './LinkPicker'
import { TagInput } from './TagInput'

interface ReferenceDraft {
  source_id: string
  title: string
  location: string
}

/** note がなければ新規作成、あれば編集する。 */
export function NoteForm({
  note,
  onSaved,
  onCancel,
}: {
  note?: NoteDetail
  onSaved: (id: string) => void
  onCancel: () => void
}) {
  const prefix = useId()
  const save = useSaveNote(note?.id)
  const [title, setTitle] = useState(note?.title ?? '')
  const [kind, setKind] = useState(note?.kind ?? '')
  const [body, setBody] = useState(note?.body ?? '')
  const [tags, setTags] = useState(note?.tags ?? [])
  const [references, setReferences] = useState<ReferenceDraft[]>(
    (note?.references ?? []).map((r) => ({ ...r, location: r.location ?? '' })),
  )
  const [related, setRelated] = useState(note?.related_notes ?? [])

  const valid = title.trim() !== '' && kind.trim() !== '' && body.trim() !== ''

  function onSubmit(event: FormEvent) {
    event.preventDefault()
    if (!valid) {
      return
    }
    save.mutate(
      {
        title,
        kind,
        body,
        references: references.map((r) => ({
          source_id: r.source_id,
          location: r.location.trim() === '' ? null : r.location,
        })),
        tags,
        related_notes: related.map((r) => r.id),
      },
      { onSuccess: ({ id }) => onSaved(id) },
    )
  }

  return (
    <form
      onSubmit={onSubmit}
      className="space-y-5"
      aria-label={note === undefined ? 'ノートの新規作成' : 'ノートの編集'}
    >
      <FormField
        id={`${prefix}-title`}
        label="タイトル"
        required
        count={title.length}
        max={LIMITS.title}
      >
        <Input
          id={`${prefix}-title`}
          value={title}
          maxLength={LIMITS.title}
          onChange={(event) => setTitle(event.target.value)}
        />
      </FormField>
      <FormField id={`${prefix}-kind`} label="種類" required count={kind.length} max={LIMITS.kind}>
        <Input
          id={`${prefix}-kind`}
          value={kind}
          maxLength={LIMITS.kind}
          onChange={(event) => setKind(event.target.value)}
        />
      </FormField>
      <FormField id={`${prefix}-body`} label="本文" required count={body.length} max={LIMITS.body}>
        <Textarea
          id={`${prefix}-body`}
          rows={12}
          value={body}
          maxLength={LIMITS.body}
          onChange={(event) => setBody(event.target.value)}
        />
      </FormField>

      <section className="space-y-2" aria-label="タグ">
        <h3 className="text-sm font-medium">タグ</h3>
        <TagInput tags={tags} onChange={setTags} />
      </section>

      <section className="space-y-2" aria-label="参照する資料">
        <h3 className="text-sm font-medium">
          参照する資料{' '}
          <span className="text-xs font-normal text-muted-foreground">
            {references.length} / {LIMITS.references}
          </span>
        </h3>
        {references.length > 0 && (
          <ul className="space-y-2">
            {references.map((reference, index) => (
              <li key={reference.source_id} className="flex items-center gap-2">
                <span className="min-w-0 flex-1 truncate text-sm">{reference.title}</span>
                <Input
                  aria-label={`${reference.title} の参照箇所`}
                  className="w-40"
                  placeholder="参照箇所(任意)"
                  value={reference.location}
                  maxLength={LIMITS.location}
                  onChange={(event) =>
                    setReferences(
                      references.map((r, i) =>
                        i === index ? { ...r, location: event.target.value } : r,
                      ),
                    )
                  }
                />
                <Button
                  type="button"
                  size="icon"
                  variant="ghost"
                  aria-label={`資料 ${reference.title} を外す`}
                  onClick={() => setReferences(references.filter((_, i) => i !== index))}
                >
                  <X />
                </Button>
              </li>
            ))}
          </ul>
        )}
        <LinkPicker
          kind="source"
          label="資料を探す"
          excludeIds={references.map((r) => r.source_id)}
          disabled={references.length >= LIMITS.references}
          onPick={(item) =>
            setReferences([...references, { source_id: item.id, title: item.title, location: '' }])
          }
        />
      </section>

      <section className="space-y-2" aria-label="関連ノート">
        <h3 className="text-sm font-medium">
          関連ノート{' '}
          <span className="text-xs font-normal text-muted-foreground">
            {related.length} / {LIMITS.relatedNotes}
          </span>
        </h3>
        {related.length > 0 && (
          <ul className="space-y-1">
            {related.map((item) => (
              <li key={item.id} className="flex items-center justify-between gap-2 text-sm">
                <span className="min-w-0 truncate">{item.title}</span>
                <Button
                  type="button"
                  size="icon"
                  variant="ghost"
                  aria-label={`関連ノート ${item.title} を外す`}
                  onClick={() => setRelated(related.filter((r) => r.id !== item.id))}
                >
                  <X />
                </Button>
              </li>
            ))}
          </ul>
        )}
        <LinkPicker
          kind="note"
          label="関連ノートを探す"
          excludeIds={[...(note === undefined ? [] : [note.id]), ...related.map((r) => r.id)]}
          disabled={related.length >= LIMITS.relatedNotes}
          onPick={(item) => setRelated([...related, item])}
        />
      </section>

      {save.error !== null && <ErrorMessage message={toErrorMessage(save.error)} />}

      <div className="flex gap-2">
        <Button type="submit" disabled={!valid || save.isPending}>
          {save.isPending && <LoaderCircle className="animate-spin" />}
          保存
        </Button>
        <Button type="button" variant="outline" onClick={onCancel} disabled={save.isPending}>
          キャンセル
        </Button>
      </div>
    </form>
  )
}
