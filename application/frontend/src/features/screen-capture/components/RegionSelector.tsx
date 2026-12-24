import { useEffect, useRef, useState, type PointerEvent } from 'react'
import { Camera } from 'lucide-react'
import { Button } from '@/shared/ui/button'
import { MIN_REGION_PIXELS, toRegion, type Point, type Region } from '../region'
import type { Still } from '../types'

function position(event: PointerEvent): Point {
  const rect = event.currentTarget.getBoundingClientRect()
  return {
    x: (event.clientX - rect.left) / rect.width,
    y: (event.clientY - rect.top) / rect.height,
  }
}

/** 静止画の上をドラッグして、撮影する範囲を選ぶ。 */
export function RegionSelector({
  still,
  onConfirm,
}: {
  still: Still
  onConfirm: (region: Region) => void
}) {
  const imageRef = useRef<HTMLImageElement>(null)
  const [drag, setDrag] = useState<{ from: Point; to: Point; active: boolean } | null>(null)

  useEffect(() => {
    const url = URL.createObjectURL(still.blob)
    if (imageRef.current) imageRef.current.src = url
    return () => URL.revokeObjectURL(url)
  }, [still])

  const region = drag && toRegion(drag.from, drag.to, still.width, still.height)

  return (
    <div className="space-y-3">
      <p className="text-sm">
        撮影する範囲をドラッグして指定してください。やり直すには、もう一度ドラッグします。
      </p>
      <div
        data-testid="region-area"
        className="relative mx-auto w-fit max-w-full cursor-crosshair touch-none overflow-hidden rounded-lg border select-none"
        onPointerDown={(event) => {
          if (!event.isPrimary || event.button !== 0) return
          event.currentTarget.setPointerCapture(event.pointerId)
          const from = position(event)
          setDrag({ from, to: from, active: true })
        }}
        onPointerMove={(event) => {
          if (drag?.active && event.isPrimary) setDrag({ ...drag, to: position(event) })
        }}
        onPointerUp={(event) => {
          if (drag?.active && event.isPrimary)
            setDrag({ ...drag, to: position(event), active: false })
        }}
        onPointerCancel={() => setDrag(null)}
      >
        <img
          ref={imageRef}
          alt="範囲を指定する静止画"
          draggable={false}
          className="pointer-events-none block max-h-[60vh] max-w-full"
        />
        {region && (
          <div
            className="pointer-events-none absolute ring-2 ring-sky-400"
            style={{
              left: `${(region.x / still.width) * 100}%`,
              top: `${(region.y / still.height) * 100}%`,
              width: `${(region.width / still.width) * 100}%`,
              height: `${(region.height / still.height) * 100}%`,
              boxShadow: '0 0 0 100vmax rgb(0 0 0 / 55%)',
            }}
          />
        )}
      </div>
      {drag && !drag.active && !region && (
        <p role="alert" className="text-sm text-destructive">
          範囲が小さすぎます。縦横とも {MIN_REGION_PIXELS} 画素以上にしてください。
        </p>
      )}
      <Button disabled={!region || drag?.active} onClick={() => region && onConfirm(region)}>
        <Camera />
        この範囲で記録開始
      </Button>
    </div>
  )
}
