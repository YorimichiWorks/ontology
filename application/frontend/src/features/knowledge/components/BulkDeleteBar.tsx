import { LoaderCircle, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Button } from '@/shared/ui/button'
import { useBulkDelete } from '../hooks/use-bulk-delete'
import type { BulkDeleteResult } from '../hooks/use-bulk-delete'
import type { Entry } from '../types'
import { ErrorMessage } from './ErrorMessage'

const IN_USE = {
  source: { reason: 'ノートから参照されている', action: '参照を外して削除' },
  tag: { reason: 'ノートに付いている', action: 'ノートから外して削除' },
}

/** 削除の確認中、実行中、使用中の項目の確認中は、選択を変えられないようにする。 */
export function useBulkDeleteFlow(onDeleted: (deleted: Entry[]) => void) {
  const mutation = useBulkDelete()
  const [confirming, setConfirming] = useState(false)
  const [result, setResult] = useState<BulkDeleteResult | null>(null)

  function run(entries: Entry[], force: boolean) {
    // 使用中の項目を続けて削除するときは、先に失敗した分の表示を残す。
    const failed = force ? (result?.failed ?? []) : []
    mutation.mutate(
      { entries, force },
      {
        onSuccess: (next) => {
          setConfirming(false)
          setResult({ ...next, failed: [...failed, ...next.failed] })
          onDeleted(next.deleted)
        },
      },
    )
  }

  return {
    confirming,
    result,
    pending: mutation.isPending,
    locked: confirming || mutation.isPending || (result?.inUse.length ?? 0) > 0,
    start: () => {
      setResult(null)
      setConfirming(true)
    },
    cancel: () => {
      setConfirming(false)
      setResult((current) => current && { ...current, inUse: [] })
    },
    run,
  }
}

function Titles({ entries }: { entries: Entry[] }) {
  return (
    <ul className="max-h-32 list-disc overflow-y-auto pl-5 text-sm">
      {entries.map((entry) => (
        <li key={entry.id} className="break-words">
          {entry.title}
        </li>
      ))}
    </ul>
  )
}

/** 一覧の上に置く、全選択、まとめて削除、その確認と結果。 */
export function BulkDeleteBar({
  entries,
  selected,
  onSelectAll,
  flow,
}: {
  entries: Entry[]
  selected: Entry[]
  onSelectAll: (checked: boolean) => void
  flow: ReturnType<typeof useBulkDeleteFlow>
}) {
  const { confirming, result, pending, locked } = flow
  const inUse = result?.inUse ?? []
  const failed = result?.failed ?? []
  const inUseText =
    inUse[0] === undefined || inUse[0].type === 'note' ? null : IN_USE[inUse[0].type]

  return (
    <div className="space-y-2">
      {entries.length > 0 && (
        <div className="flex min-h-8 items-center justify-between gap-2 px-4">
          <label className="flex items-center gap-3 text-sm">
            <input
              type="checkbox"
              className="size-4 accent-primary"
              checked={selected.length === entries.length}
              disabled={locked}
              onChange={(event) => onSelectAll(event.target.checked)}
            />
            表示中をすべて選択
          </label>
          {selected.length > 0 && !locked && (
            <div className="flex items-center gap-2">
              <span className="text-sm text-muted-foreground">{selected.length}件選択中</span>
              <Button variant="outline" size="sm" onClick={flow.start}>
                <Trash2 />
                まとめて削除
              </Button>
            </div>
          )}
        </div>
      )}

      {confirming && (
        <div
          role="group"
          aria-label="まとめて削除の確認"
          className="space-y-3 rounded-xl border border-destructive/40 p-4"
        >
          <p className="text-sm">{selected.length}件を削除しますか? 元に戻せません。</p>
          <Titles entries={selected} />
          <div className="flex gap-2">
            <Button
              variant="destructive"
              disabled={pending}
              onClick={() => flow.run(selected, false)}
            >
              {pending && <LoaderCircle className="animate-spin" />}
              削除する
            </Button>
            <Button variant="outline" disabled={pending} onClick={flow.cancel}>
              キャンセル
            </Button>
          </div>
        </div>
      )}

      {inUseText !== null && (
        <div
          role="group"
          aria-label="使用中の項目の削除の確認"
          className="space-y-3 rounded-xl border border-destructive/40 p-4"
        >
          <p className="text-sm">
            {inUse.length}件は{inUseText.reason}ため、削除していません。
          </p>
          <Titles entries={inUse} />
          <div className="flex flex-wrap gap-2">
            <Button variant="destructive" disabled={pending} onClick={() => flow.run(inUse, true)}>
              {pending && <LoaderCircle className="animate-spin" />}
              {inUseText.action}
            </Button>
            <Button variant="outline" disabled={pending} onClick={flow.cancel}>
              キャンセル
            </Button>
          </div>
        </div>
      )}

      {failed.length > 0 && (
        <ErrorMessage
          message={[
            `${failed.length}件を削除できませんでした。`,
            ...failed.map(({ entry, message }) => `${entry.title}: ${message}`),
          ].join('\n')}
        />
      )}
    </div>
  )
}
