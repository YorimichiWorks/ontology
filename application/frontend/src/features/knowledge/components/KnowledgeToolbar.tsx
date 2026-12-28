import { Search } from 'lucide-react'
import { useId, useState } from 'react'
import type { FormEvent } from 'react'
import { NavLink, useSearchParams } from 'react-router-dom'
import { Button } from '@/shared/ui/button'
import { Input } from '@/shared/ui/input'
import { cn } from '@/shared/lib/utils'
import { useTags } from '../hooks/use-entries'
import { LIMITS } from '../lib/limits'
import { TYPES, listPath } from '../lib/paths'
import type { KnowledgeType } from '../types'

/** 種別の切り替えと、検索語・絞り込みの入力。条件は URL に持ち、リンクで共有できる。 */
export function KnowledgeToolbar({ type }: { type: KnowledgeType }) {
  const [params, setParams] = useSearchParams()
  const q = params.get('q') ?? ''
  const kind = params.get('kind') ?? ''
  const tag = params.get('tag') ?? ''
  const tags = useTags().data ?? []
  const prefix = useId()
  const searching = q.trim() !== ''

  // 入力中の値。検索ボタンを押したときに URL へ反映する。
  const [draft, setDraft] = useState({ q, kind, tag })

  function onSubmit(event: FormEvent) {
    event.preventDefault()
    const next = new URLSearchParams()
    for (const [key, value] of Object.entries(draft)) {
      if (value.trim() !== '') {
        next.set(key, value.trim())
      }
    }
    setParams(next)
  }

  return (
    <div className="space-y-3">
      <nav aria-label="種別" className="flex gap-1 rounded-lg bg-muted p-1">
        {TYPES.map((item) => (
          <NavLink
            key={item.type}
            to={listPath(item.type, params.toString() === '' ? '' : `?${params.toString()}`)}
            className={({ isActive }) =>
              cn(
                'flex-1 rounded-md px-3 py-1.5 text-center text-sm font-medium transition-colors',
                isActive
                  ? 'bg-background text-foreground shadow-xs'
                  : 'text-muted-foreground hover:text-foreground',
              )
            }
          >
            {item.label}
          </NavLink>
        ))}
      </nav>

      <form onSubmit={onSubmit} role="search" aria-label="ナレッジの検索" className="space-y-2">
        <div className="flex gap-2">
          <Input
            aria-label="検索語"
            value={draft.q}
            maxLength={200}
            placeholder="キーワードまたは ID で検索"
            onChange={(event) => setDraft({ ...draft, q: event.target.value })}
          />
          <Button type="submit">
            <Search />
            検索
          </Button>
        </div>
        {type !== 'tags' && (
          <div className="flex gap-2">
            <Input
              aria-label="種類で絞り込む"
              value={draft.kind}
              maxLength={LIMITS.kind}
              placeholder="種類で絞り込む"
              onChange={(event) => setDraft({ ...draft, kind: event.target.value })}
            />
            {type === 'notes' && (
              <select
                id={`${prefix}-tag`}
                aria-label="タグで絞り込む"
                value={draft.tag}
                className="h-9 min-w-0 rounded-md border bg-background px-2 text-sm dark:border-input dark:bg-input/30"
                onChange={(event) => setDraft({ ...draft, tag: event.target.value })}
              >
                <option value="">タグ: すべて</option>
                {tags.map((item) => (
                  <option key={item.name} value={item.name}>
                    {item.name} ({item.note_count})
                  </option>
                ))}
              </select>
            )}
          </div>
        )}
        {searching && type !== 'tags' && (kind !== '' || tag !== '') && (
          <p className="text-xs text-muted-foreground">
            検索語があるときは、種類とタグの絞り込みは使いません。
          </p>
        )}
      </form>
    </div>
  )
}
