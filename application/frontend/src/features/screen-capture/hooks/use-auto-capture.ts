import { useCallback, useEffect, useRef, useState } from 'react'
import { AutoCaptureDetector } from '../auto-capture-detector'
import { startDisplayCapture } from '../capture-session'
import { isSameFrame } from '../frame-diff'
import { startTicker as startWorkerTicker } from '../ticker'
import type { StopTicker } from '../ticker'
import type { CapturedImage, CaptureSession, Thumbnail } from '../types'

/** 画面を確かめる間隔。短いほど切り替えに早く気づくが、CPU を使う。 */
export const CAPTURE_INTERVAL_MS = 500

export type CaptureStatus = 'idle' | 'starting' | 'recording'

/** 記録が終わった理由。`user` は停止ボタン、`ended` はブラウザ側での共有の停止。 */
export type StopReason = 'user' | 'idle-timeout' | 'ended' | 'error'

export interface AutoCaptureOptions {
  /** 最後の変化からこの時間、画面が変わらなければ終える。 */
  idleTimeoutMs: number
  intervalMs?: number
  startSession?: () => Promise<CaptureSession>
  startTicker?: (intervalMs: number, onTick: () => void) => StopTicker
  now?: () => number
  /** 1枚撮って一覧に加えたときに呼ぶ。 */
  onCaptured?: () => void
  /** 記録が終わったときに呼ぶ。ページを離れて終わったときは呼ばない。 */
  onStopped?: (reason: StopReason) => void
}

interface Running {
  session: CaptureSession
  stopTicker: StopTicker
}

/**
 * 共有された画面を一定間隔で確かめ、画面が変わって落ち着くたびに1枚撮る。
 * 判定は `AutoCaptureDetector` が行い、このフックは共有、タイマー、画像の保持を受け持つ。
 */
export function useAutoCapture({
  idleTimeoutMs,
  intervalMs = CAPTURE_INTERVAL_MS,
  startSession = startDisplayCapture,
  startTicker = startWorkerTicker,
  now = Date.now,
  onCaptured,
  onStopped,
}: AutoCaptureOptions) {
  const [status, setStatus] = useState<CaptureStatus>('idle')
  const [stopReason, setStopReason] = useState<StopReason | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [images, setImages] = useState<CapturedImage[]>([])
  const [stream, setStream] = useState<MediaStream | null>(null)

  // タイマーから呼ぶ処理は描画を待たずに最新の値を読むため、ref にも持つ。
  const imagesRef = useRef<CapturedImage[]>([])
  const runningRef = useRef<Running | null>(null)
  const startingRef = useRef(false)
  const mountedRef = useRef(true)
  const nextIdRef = useRef(1)
  // 記録中に呼び出し側の設定(音のオン・オフなど)が変わっても、最新のものを呼ぶ。
  const onCapturedRef = useRef(onCaptured)
  const onStoppedRef = useRef(onStopped)
  useEffect(() => {
    onCapturedRef.current = onCaptured
    onStoppedRef.current = onStopped
  }, [onCaptured, onStopped])

  const updateImages = useCallback((update: (images: CapturedImage[]) => CapturedImage[]) => {
    imagesRef.current = update(imagesRef.current)
    setImages(imagesRef.current)
  }, [])

  const halt = useCallback((reason: StopReason) => {
    const running = runningRef.current
    if (running === null) return
    runningRef.current = null
    running.stopTicker()
    running.session.stop()
    if (!mountedRef.current) return
    setStream(null)
    setStatus('idle')
    setStopReason(reason)
    onStoppedRef.current?.(reason)
  }, [])

  const start = useCallback(async () => {
    if (runningRef.current !== null || startingRef.current) return
    startingRef.current = true
    setError(null)
    setStopReason(null)
    setStatus('starting')

    let session: CaptureSession
    try {
      session = await startSession()
    } catch (e) {
      startingRef.current = false
      if (!mountedRef.current) return
      setStatus('idle')
      // 共有の選択を取り消しただけなら、エラーとして見せない。
      if (!(e instanceof DOMException && e.name === 'NotAllowedError')) {
        setError('画面の共有を開始できませんでした。')
      }
      return
    }
    startingRef.current = false
    if (!mountedRef.current) {
      session.stop()
      return
    }

    const isCaptured = (thumbnail: Thumbnail) =>
      imagesRef.current.some((image) => isSameFrame(image.thumbnail, thumbnail))
    const detector = new AutoCaptureDetector(idleTimeoutMs, now(), isCaptured)
    const running: Running = { session, stopTicker: () => {} }
    const isCurrent = () => runningRef.current === running
    let busy = false

    const tick = async () => {
      // 前回のフレームの処理(PNG への変換など)が終わるまで、次を取り出さない。
      if (busy || !isCurrent()) return
      busy = true
      let frame
      try {
        frame = await session.grab()
        if (!isCurrent()) return
        const observation = detector.observe(frame.thumbnail, now())
        if (observation === 'capture') {
          const blob = await frame.toPng()
          if (!mountedRef.current) return
          const image: CapturedImage = {
            id: nextIdRef.current++,
            blob,
            url: URL.createObjectURL(blob),
            thumbnail: frame.thumbnail,
          }
          updateImages((current) => [...current, image])
          onCapturedRef.current?.()
        } else if (observation === 'idle-timeout') {
          halt('idle-timeout')
        }
      } catch {
        if (!isCurrent()) return
        setError('画面を取得できませんでした。')
        halt('error')
      } finally {
        frame?.close()
        busy = false
      }
    }

    runningRef.current = running
    session.onEnded(() => {
      if (isCurrent()) halt('ended')
    })
    running.stopTicker = startTicker(intervalMs, () => void tick())
    setStream(session.stream)
    setStatus('recording')
  }, [halt, idleTimeoutMs, intervalMs, now, startSession, startTicker, updateImages])

  const stop = useCallback(() => halt('user'), [halt])

  const remove = useCallback(
    (id: number) => {
      updateImages((current) => {
        const target = current.find((image) => image.id === id)
        if (target !== undefined) URL.revokeObjectURL(target.url)
        return current.filter((image) => image.id !== id)
      })
    },
    [updateImages],
  )

  const clear = useCallback(() => {
    updateImages((current) => {
      current.forEach((image) => URL.revokeObjectURL(image.url))
      return []
    })
  }, [updateImages])

  // ページを離れたら、共有を止めて画像を解放する。
  useEffect(() => {
    mountedRef.current = true
    return () => {
      mountedRef.current = false
      halt('user')
      imagesRef.current.forEach((image) => URL.revokeObjectURL(image.url))
    }
  }, [halt])

  return { status, stopReason, error, images, stream, start, stop, remove, clear }
}
