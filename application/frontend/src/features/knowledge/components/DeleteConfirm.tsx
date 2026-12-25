import { LoaderCircle } from 'lucide-react'
import { ApiError } from '@/api'
import { Button } from '@/shared/ui/button'
import { toErrorMessage } from '../lib/format'
import { ErrorMessage } from './ErrorMessage'

/**
 * 削除の確認。inUseNote を渡すと、使用中(409)で失敗したあとは、
 * 影響を示して force つきの削除に切り替える。
 */
export function DeleteConfirm({
  label,
  question,
  inUseNote,
  pending,
  error,
  onConfirm,
  onCancel,
}: {
  label: string
  question: string
  inUseNote?: string
  pending: boolean
  error: Error | null
  onConfirm: (force: boolean) => void
  onCancel: () => void
}) {
  const inUseMessage =
    inUseNote !== undefined && error instanceof ApiError && error.status === 409
      ? error.message
      : null
  const inUse = inUseMessage !== null

  return (
    <div
      role="group"
      aria-label={label}
      className="space-y-3 rounded-xl border border-destructive/40 p-4"
    >
      <p className="break-words text-sm">{inUse ? `${inUseMessage} ${inUseNote}` : question}</p>
      {error !== null && !inUse && <ErrorMessage message={toErrorMessage(error)} />}
      <div className="flex gap-2">
        <Button variant="destructive" disabled={pending} onClick={() => onConfirm(inUse)}>
          {pending && <LoaderCircle className="animate-spin" />}
          {inUse ? '参照を外して削除' : '削除する'}
        </Button>
        <Button variant="outline" disabled={pending} onClick={onCancel}>
          キャンセル
        </Button>
      </div>
    </div>
  )
}
