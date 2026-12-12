import { useCallback, useEffect, useRef, useState } from 'react'

const FALLBACK_HEIGHT = 600

/** 固定の行の高さで、見えている範囲(と前後の余白)の行だけを描画するための範囲を返す。 */
export function useVirtualWindow(count: number, rowHeight: number, overscan = 6) {
  const containerRef = useRef<HTMLDivElement>(null)
  const [scrollTop, setScrollTop] = useState(0)
  const [viewportHeight, setViewportHeight] = useState(FALLBACK_HEIGHT)

  useEffect(() => {
    const element = containerRef.current
    if (element === null) {
      return
    }
    const measure = () => setViewportHeight(element.clientHeight || FALLBACK_HEIGHT)
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  const onScroll = useCallback(() => {
    setScrollTop(containerRef.current?.scrollTop ?? 0)
  }, [])

  const start = Math.max(0, Math.floor(scrollTop / rowHeight) - overscan)
  const end = Math.min(count, Math.ceil((scrollTop + viewportHeight) / rowHeight) + overscan)
  return { containerRef, onScroll, start, end, totalHeight: count * rowHeight }
}
