import { LoaderCircle } from 'lucide-react'
import { useId, useState } from 'react'
import type { FormEvent } from 'react'
import { Button } from '@/shared/ui/button'
import { Input, Textarea } from '@/shared/ui/input'
import { useUpdateSource } from '../hooks/use-details'
import { toErrorMessage } from '../lib/format'
import { LIMITS } from '../lib/limits'
import type { SourceDetail } from '../types'
import { ErrorMessage } from './ErrorMessage'
import { FormField } from './FormField'

export function SourceForm({ source, onDone }: { source: SourceDetail; onDone: () => void }) {
  const prefix = useId()
  const update = useUpdateSource(source.id)
  const [title, setTitle] = useState(source.title)
  const [kind, setKind] = useState(source.kind)
  const [url, setUrl] = useState(source.url ?? '')
  const [summary, setSummary] = useState(source.summary ?? '')

  const valid = title.trim() !== '' && kind.trim() !== ''

  function onSubmit(event: FormEvent) {
    event.preventDefault()
    if (valid) {
      // url と summary は、空文字列を送ると削除される。
      update.mutate({ title, kind, url, summary }, { onSuccess: onDone })
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-5" aria-label="資料の編集">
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
      <FormField id={`${prefix}-url`} label="URL" count={url.length} max={LIMITS.url}>
        <Input
          id={`${prefix}-url`}
          value={url}
          maxLength={LIMITS.url}
          inputMode="url"
          onChange={(event) => setUrl(event.target.value)}
        />
      </FormField>
      <FormField id={`${prefix}-summary`} label="要約" count={summary.length} max={LIMITS.summary}>
        <Textarea
          id={`${prefix}-summary`}
          rows={6}
          value={summary}
          maxLength={LIMITS.summary}
          onChange={(event) => setSummary(event.target.value)}
        />
      </FormField>

      {update.error !== null && <ErrorMessage message={toErrorMessage(update.error)} />}

      <div className="flex gap-2">
        <Button type="submit" disabled={!valid || update.isPending}>
          {update.isPending && <LoaderCircle className="animate-spin" />}
          保存
        </Button>
        <Button type="button" variant="outline" onClick={onDone} disabled={update.isPending}>
          キャンセル
        </Button>
      </div>
    </form>
  )
}
