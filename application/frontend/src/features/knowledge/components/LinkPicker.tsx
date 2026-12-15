import { Plus } from 'lucide-react'
import { useState } from 'react'
import type { KeyboardEvent } from 'react'
import { Button } from '@/shared/ui/button'
import { Input } from '@/shared/ui/input'
import { useSearchResults } from '../hooks/use-entries'
import { toErrorMessage } from '../lib/format'
import type { LinkedItem } from '../types'

/** 資料またはノートを検索して選ぶ。選んだものは onPick で親に渡す。 */
export function LinkPicker({
  kind,
  label,
  excludeIds,
  disabled,
  onPick,
}: {
  kind: 'source' | 'note'
  label: string
  excludeIds: string[]
  disabled?: boolean
  onPick: (item: LinkedItem) => void
}) {
  const [draft, setDraft] = useState('')
  const [submitted, setSubmitted] = useState('')
  const search = useSearchResults(submitted)
  const candidates = (search.data?.results ?? []).filter(
    (result) => result.type === kind && !excludeIds.includes(result.id),
  )

  // 編集フォームの中に置くため、form は使わない(form の入れ子は不正)。
  function submit() {
    setSubmitted(draft)
  }

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    // 日本語入力の変換を確定する Enter では検索しない。
    if (event.key === 'Enter' && !event.nativeEvent.isComposing) {
      event.preventDefault()
      submit()
    }
  }

  return (
    <div className="space-y-2 rounded-lg border border-dashed p-3">
      <div className="flex gap-2" role="search" aria-label={label}>
        <Input
          aria-label={label}
          value={draft}
          disabled={disabled}
          placeholder="キーワードで探す"
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={onKeyDown}
        />
        <Button
          type="button"
          variant="outline"
          disabled={disabled || draft.trim() === ''}
          onClick={submit}
        >
          探す
        </Button>
      </div>
      {search.error !== null && (
        <p role="alert" className="text-sm text-destructive">
          {toErrorMessage(search.error)}
        </p>
      )}
      {submitted.trim() !== '' && search.isSuccess && candidates.length === 0 && (
        <p className="text-sm text-muted-foreground">追加できる候補はありません。</p>
      )}
      {candidates.length > 0 && (
        <ul className="space-y-1">
          {candidates.map((candidate) => (
            <li key={candidate.id} className="flex items-center justify-between gap-2 text-sm">
              <span className="min-w-0 truncate">{candidate.title}</span>
              <Button
                type="button"
                size="sm"
                variant="ghost"
                disabled={disabled}
                aria-label={`${candidate.title} を追加`}
                onClick={() => onPick({ id: candidate.id, title: candidate.title })}
              >
                <Plus />
                追加
              </Button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
