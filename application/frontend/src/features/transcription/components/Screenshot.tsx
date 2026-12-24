import { Camera } from 'lucide-react'
import { useEffect, useRef, useState, type PointerEvent } from 'react'
import { Button } from '@/shared/ui/button'
import { crop, region, type Point } from '../lib/crop'
import { MAX_IMAGE_BYTES, MAX_IMAGES } from '../lib/limits'

function position(e: PointerEvent) {
  const r = e.currentTarget.getBoundingClientRect()
  const clamp = (n: number) => Math.min(1, Math.max(0, n))
  return { x: clamp((e.clientX - r.left) / r.width), y: clamp((e.clientY - r.top) / r.height) }
}

export function Screenshot({
  addFiles,
  count,
  disabled,
}: {
  addFiles: (files: File[]) => Promise<void>
  count: number
  disabled: boolean
}) {
  const video = useRef<HTMLVideoElement>(null)
  const current = useRef<MediaStream | null>(null)
  const [active, setActive] = useState(false)
  const [busy, setBusy] = useState(false)
  const [message, notify] = useState('')
  const [origin, setOrigin] = useState<Point | null>(null)
  const [box, setBox] = useState<ReturnType<typeof region> | null>(null)
  useEffect(
    () => () => {
      current.current?.getTracks().forEach((t) => t.stop())
      current.current = null
    },
    [],
  )

  function reset() {
    setOrigin(null)
    setBox(null)
  }
  function stop() {
    current.current?.getTracks().forEach((t) => t.stop())
    current.current = null
    if (video.current) video.current.srcObject = null
    setActive(false)
    reset()
    notify('共有を終了しました。')
  }
  async function start() {
    setBusy(true)
    notify('')
    try {
      const stream = await navigator.mediaDevices.getDisplayMedia({
        video: { displaySurface: 'browser' },
        audio: false,
      })
      const track = stream.getVideoTracks()[0]
      if (
        !video.current ||
        track?.getSettings().displaySurface !== 'browser' ||
        track.readyState === 'ended'
      ) {
        stream.getTracks().forEach((t) => t.stop())
        notify('共有対象に「Chrome タブ」を選んでください。')
        return
      }
      current.current = stream
      track.addEventListener(
        'ended',
        () => {
          if (current.current === stream) stop()
        },
        { once: true },
      )
      setActive(true)
      video.current.srcObject = stream
      await video.current.play()
    } catch {
      stop()
      notify('共有を開始できませんでした。Chromeでタブの共有を許可してください。')
    } finally {
      setBusy(false)
    }
  }
  async function capture() {
    const stream = current.current
    if (!stream || !video.current || !box) return
    setBusy(true)
    try {
      const blob = await crop(video.current, box)
      if (stream !== current.current) return
      if (blob.size > MAX_IMAGE_BYTES) {
        notify('5 MiBを超えています。範囲を小さくしてください。')
        return
      }
      const file = new File([blob], `capture-${Date.now()}.png`, { type: 'image/png' })
      await addFiles([file])
      if (stream === current.current) notify(`${file.name} を追加しました。`)
    } catch {
      if (stream === current.current) notify('撮影できませんでした。範囲を確認してください。')
    } finally {
      setBusy(false)
    }
  }
  const supported = !!navigator.mediaDevices?.getDisplayMedia && 'OffscreenCanvas' in globalThis
  return (
    <section className="space-y-3">
      {!active && (
        <Button
          variant="outline"
          disabled={!supported || busy || disabled || count >= MAX_IMAGES}
          onClick={start}
        >
          <Camera />
          スクリーンショットを撮る
        </Button>
      )}
      {!supported && (
        <p className="text-sm text-muted-foreground">
          撮影にはPC版ChromeのHTTPS環境またはlocalhostが必要です。
        </p>
      )}
      <div hidden={!active} className="space-y-3 rounded-lg border p-4">
        <p className="text-sm">
          プレビューをドラッグして範囲を指定してください。ページをめくった後も同じ範囲で撮影できます。
        </p>
        <div
          className="mx-auto relative w-fit max-w-full overflow-hidden touch-none select-none cursor-crosshair"
          onPointerDown={(e) => {
            if (!e.isPrimary || e.button !== 0 || busy) return
            e.currentTarget.setPointerCapture(e.pointerId)
            setOrigin(position(e))
            setBox(null)
            notify('')
          }}
          onPointerMove={(e) => {
            if (origin && e.isPrimary) setBox(region(origin, position(e)))
          }}
          onPointerUp={(e) => {
            if (origin && e.isPrimary) {
              setBox(region(origin, position(e)))
              setOrigin(null)
            }
          }}
          onPointerCancel={reset}
        >
          <video
            ref={video}
            muted
            playsInline
            className="block max-h-[55vh] max-w-full pointer-events-none"
            onResize={() => {
              reset()
              notify('撮影範囲を指定してください。')
            }}
          />
          {box && (
            <div
              className="absolute pointer-events-none ring-2 ring-sky-400"
              style={{
                left: box.left * 100 + '%',
                top: box.top * 100 + '%',
                width: (box.right - box.left) * 100 + '%',
                height: (box.bottom - box.top) * 100 + '%',
                boxShadow: '0 0 0 100vmax rgb(0 0 0 / 55%)',
              }}
            />
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            disabled={
              busy ||
              disabled ||
              !!origin ||
              !box ||
              box.left === box.right ||
              box.top === box.bottom ||
              count >= MAX_IMAGES
            }
            onClick={capture}
          >
            <Camera />
            撮影して追加
          </Button>
          <Button variant="outline" onClick={reset}>
            範囲を再指定
          </Button>
          <Button variant="outline" onClick={stop}>
            共有を終了
          </Button>
        </div>
      </div>
      <p role="status" className="text-sm text-muted-foreground">
        {count >= MAX_IMAGES ? '画像数の上限に達しました。' : message}
      </p>
    </section>
  )
}
