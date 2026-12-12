import { useVirtualWindow } from '../hooks/use-virtual-window'
import type { ImageItem } from '../types'
import { ImageRow, ROW_HEIGHT } from './ImageRow'

/** 1000 枚でも描画が重くならないよう、見えている範囲の行だけを描画する。 */
export function ImageList({
  items,
  onMove,
}: {
  items: readonly ImageItem[]
  onMove: (id: string, delta: -1 | 1) => void
}) {
  const { containerRef, onScroll, start, end, totalHeight } = useVirtualWindow(
    items.length,
    ROW_HEIGHT,
  )
  return (
    <div
      ref={containerRef}
      onScroll={onScroll}
      className="h-[28rem] overflow-y-auto rounded-xl border bg-card"
    >
      <ul aria-label="画像の一覧" className="relative" style={{ height: totalHeight }}>
        {items.slice(start, end).map((item, offset) => {
          const index = start + offset
          return (
            <ImageRow
              key={item.id}
              item={item}
              position={index + 1}
              isFirst={index === 0}
              isLast={index === items.length - 1}
              onMove={onMove}
              style={{ top: index * ROW_HEIGHT, height: ROW_HEIGHT }}
            />
          )
        })}
      </ul>
    </div>
  )
}
