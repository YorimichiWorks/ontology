import { X } from 'lucide-react'
import { useId, useState } from 'react'
import type { KeyboardEvent } from 'react'
import { Button } from '@/shared/ui/button'
import { Input } from '@/shared/ui/input'
import { useTags } from '../hooks/use-entries'
import { LIMITS } from '../lib/limits'

/** タグをチップで編集する。既存のタグを候補に出し、表記ゆれを減らす。 */
export function TagInput({
  tags,
  onChange,
}: {
  tags: string[]
  onChange: (tags: string[]) => void
}) {
  const [draft, setDraft] = useState('')
  const listId = useId()
  const existing = useTags().data ?? []
  const full = tags.length >= LIMITS.tags

  function add() {
    const name = draft.trim()
    if (name !== '' && !tags.includes(name) && !full) {
      onChange([...tags, name])
    }
    setDraft('')
  }

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    // 日本語入力の変換を確定する Enter では追加しない。
    if (event.key === 'Enter' && !event.nativeEvent.isComposing) {
      event.preventDefault()
      add()
    }
  }

  return (
    <div className="space-y-2">
      {tags.length > 0 && (
        <ul className="flex flex-wrap gap-1.5" aria-label="付けたタグ">
          {tags.map((tag) => (
            <li
              key={tag}
              className="inline-flex items-center gap-1 rounded-full border bg-secondary py-0.5 pl-2.5 pr-1 text-xs"
            >
              {tag}
              <button
                type="button"
                aria-label={`タグ ${tag} を外す`}
                className="rounded-full p-0.5 hover:bg-accent"
                onClick={() => onChange(tags.filter((t) => t !== tag))}
              >
                <X className="size-3" />
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="flex gap-2">
        <Input
          aria-label="タグを追加"
          list={listId}
          value={draft}
          maxLength={LIMITS.tag}
          disabled={full}
          placeholder={full ? `タグは ${LIMITS.tags} 個までです` : 'タグ名を入力して Enter'}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={onKeyDown}
        />
        <datalist id={listId}>
          {existing
            .filter((tag) => !tags.includes(tag.name))
            .map((tag) => (
              <option key={tag.name} value={tag.name} />
            ))}
        </datalist>
        <Button
          type="button"
          variant="outline"
          onClick={add}
          disabled={full || draft.trim() === ''}
        >
          追加
        </Button>
      </div>
    </div>
  )
}
