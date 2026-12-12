import { ArrowDown, ArrowUp, CircleAlert, CircleCheck, Clock, LoaderCircle } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { memo } from 'react'
import { Button } from '@/shared/ui/button'
import { cn } from '@/shared/lib/utils'
import type { ImageItem, ItemStatus } from '../types'
import { ImageThumbnail } from './ImageThumbnail'

const STATUS: Record<ItemStatus, { label: string; icon: LucideIcon; className: string }> = {
  waiting: { label: '待機中', icon: Clock, className: 'text-muted-foreground' },
  processing: {
    label: '処理中',
    icon: LoaderCircle,
    className: 'text-primary [&_svg]:animate-spin',
  },
  done: { label: '完了', icon: CircleCheck, className: 'text-emerald-600 dark:text-emerald-400' },
  failed: { label: '失敗', icon: CircleAlert, className: 'text-destructive' },
}

export const ROW_HEIGHT = 64

interface Props {
  item: ImageItem
  position: number
  isFirst: boolean
  isLast: boolean
  onMove: (id: string, delta: -1 | 1) => void
  style: React.CSSProperties
}

export const ImageRow = memo(function ImageRow({
  item,
  position,
  isFirst,
  isLast,
  onMove,
  style,
}: Props) {
  const status = STATUS[item.status]
  const Icon = status.icon
  return (
    <li style={style} className="absolute inset-x-0 flex items-center gap-3 border-b px-3">
      <span className="w-10 shrink-0 text-right text-xs tabular-nums text-muted-foreground">
        {position}
      </span>
      <ImageThumbnail file={item.file} />
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium" title={item.file.name}>
          {item.file.name}
        </p>
        <p className={cn('flex items-center gap-1 text-xs', status.className)}>
          <Icon className="size-3.5" aria-hidden />
          <span>{status.label}</span>
          {item.error !== undefined && (
            <span className="truncate text-muted-foreground">: {item.error}</span>
          )}
        </p>
      </div>
      <div className="flex shrink-0 gap-1">
        <Button
          type="button"
          variant="ghost"
          size="icon"
          aria-label={`${item.file.name} を上へ`}
          disabled={isFirst}
          onClick={() => onMove(item.id, -1)}
        >
          <ArrowUp />
        </Button>
        <Button
          type="button"
          variant="ghost"
          size="icon"
          aria-label={`${item.file.name} を下へ`}
          disabled={isLast}
          onClick={() => onMove(item.id, 1)}
        >
          <ArrowDown />
        </Button>
      </div>
    </li>
  )
})
