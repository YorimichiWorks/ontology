import { useCallback, useEffect, useRef, useState } from 'react'
import { AutoCaptureDetector } from '../auto-capture-detector'
import { startDisplayCapture } from '../capture-session'
import { isSameFrame } from '../frame-diff'
import { startTicker as startWorkerTicker } from '../ticker'
import type { StopTicker } from '../ticker'
import type { CapturedImage, CaptureFrame, CaptureSession, Thumbnail } from '../types'

/** 画面を確かめる間隔。短いほど切り替えに早く気づくが、CPU を使う。 */
export const CAPTURE_INTERVAL_MS = 300

export type CaptureStatus = 'idle' | 'starting' | 'recording'

/** 記録が終わった理由。`user` は停止ボタン、`ended` はブラウザ側での共有の停止。 */
export type StopReason = 'user' | 'idle-timeout' | 'ended' | 'error' | 'limit'

export interface AutoCaptureOptions {
  /** 最後の変化からこの時間、画面が変わらなければ終える。 */
  idleTimeoutMs: number
  intervalMs?: number
  maxImages?: number
  startSession?: (signal: AbortSignal) => Promise<CaptureSession>
  startTicker?: (intervalMs: number, onTick: () => void) => StopTicker
  now?: () => number
  /** 撮ると決めたときに呼ぶ。合図が遅れないよう、PNG への変換を待たない。 */
  onCaptured?: () => void
  /** 記録が終わったときに呼ぶ。ページを離れて終わったときは呼ばない。 */
  onStopped?: (reason: StopReason) => void
}

interface Running {
  /** 記録1回ごとに作る目印。止めたあとに届いた処理が、次の記録に混ざらないよう見分ける。 */
  token: object
  session: CaptureSession
  stopTicker: StopTicker
}

interface TickContext {
  session: CaptureSession
  detector: AutoCaptureDetector
  now: () => number
  /** この記録がまだ続いているか。 */
  isCurrent: () => boolean
  maxImages: number
  onLimit: () => void
  onDetected: () => void
  onCapture: (blob: Blob, thumbnail: Thumbnail) => void
  onIdleTimeout: () => void
  onError: () => void
}

/** タイマーの合図ごとに呼ぶ、1回分の処理を作る。フレームを取り出し、判定に応じて撮るか終える。 */
function createTick({
  session,
  detector,
  now,
  isCurrent,
  maxImages,
  onLimit,
  onDetected,
  onCapture,
  onIdleTimeout,
  onError,
}: TickContext): () => Promise<void> {
  let busy = false
  let count = 0
  let resumeAt = 0
  return async () => {
    // 前回のフレームの処理(PNG への変換など)が終わるまで、次を取り出さない。
    if (busy || !isCurrent() || now() < resumeAt) return
    busy = true
    let frame: CaptureFrame | undefined
    try {
      frame = await session.grab()
      if (!isCurrent()) return
      const observation = detector.observe(frame.thumbnail, now())
      if (observation === 'capture') {
        onDetected()
        const blob = await frame.toPng()
        if (!isCurrent()) return
        onCapture(blob, frame.thumbnail)
        if (session.advance) {
          if (++count >= maxImages) return onLimit()
          await session.advance()
          // ページ切り替え直後の読み込み画面を避ける。
          resumeAt = now() + 1000
        }
      } else if (observation === 'idle-timeout') {
        onIdleTimeout()
      }
    } catch {
      if (!isCurrent()) return
      onError()
    } finally {
      frame?.close()
      busy = false
    }
  }
}

/** 一覧の画像の、表示用の URL を解放する。 */
function revokeImages(images: CapturedImage[]): void {
  images.forEach((image) => URL.revokeObjectURL(image.url))
}

/**
 * 共有された画面を一定間隔で確かめ、画面が変わって落ち着くたびに1枚撮る。
 * 判定は `AutoCaptureDetector` が行い、このフックは共有、タイマー、画像の保持を受け持つ。
 */
export function useAutoCapture({
  idleTimeoutMs,
  intervalMs = CAPTURE_INTERVAL_MS,
  maxImages = 100,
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
  const startingRef = useRef<AbortController | null>(null)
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
    if (startingRef.current) {
      startingRef.current.abort()
      startingRef.current = null
      if (mountedRef.current) setStatus('idle')
    }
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
    const controller = new AbortController()
    startingRef.current = controller
    setError(null)
    setStopReason(null)
    setStatus('starting')

    let session: CaptureSession
    try {
      session = await startSession(controller.signal)
    } catch (e) {
      if (controller.signal.aborted) return
      startingRef.current = null
      if (!mountedRef.current) return
      setStatus('idle')
      // 共有の選択を取り消しただけなら、エラーとして見せない。
      if (!(e instanceof DOMException && e.name === 'NotAllowedError')) {
        setError('画面の共有を開始できませんでした。')
      }
      return
    }
    if (controller.signal.aborted) {
      session.stop()
      return
    }
    startingRef.current = null
    if (!mountedRef.current) {
      session.stop()
      return
    }

    // 自動モードは、離れた場所にある同じ見た目のページでも先へ進めるよう、直前の1枚とだけ比べる。
    // その画像を一覧から削除しても判定が変わらないよう、一覧とは別に持つ。
    let last: Thumbnail | null = null
    const isCaptured = (thumbnail: Thumbnail) =>
      session.advance
        ? last !== null && isSameFrame(last, thumbnail)
        : imagesRef.current.some((image) => isSameFrame(image.thumbnail, thumbnail))
    const token = {}
    const isCurrent = () => runningRef.current?.token === token
    const tick = createTick({
      session,
      detector: new AutoCaptureDetector(idleTimeoutMs, now(), isCaptured),
      now,
      isCurrent,
      maxImages,
      onLimit: () => halt('limit'),
      onDetected: () => onCapturedRef.current?.(),
      onCapture: (blob, thumbnail) => {
        const image: CapturedImage = {
          id: nextIdRef.current++,
          blob,
          url: URL.createObjectURL(blob),
          thumbnail,
        }
        last = thumbnail
        updateImages((current) => [...current, image])
      },
      onIdleTimeout: () => halt('idle-timeout'),
      onError: () => {
        setError('画面を取得できませんでした。')
        halt('error')
      },
    })

    runningRef.current = {
      token,
      session,
      stopTicker: startTicker(intervalMs, () => void tick()),
    }
    session.onEnded(() => {
      if (isCurrent()) halt('ended')
    })
    setStream(session.stream)
    setStatus('recording')
  }, [halt, maxImages, idleTimeoutMs, intervalMs, now, startSession, startTicker, updateImages])

  const stop = useCallback(() => halt('user'), [halt])

  const remove = useCallback(
    (id: number) => {
      updateImages((current) => {
        revokeImages(current.filter((image) => image.id === id))
        return current.filter((image) => image.id !== id)
      })
    },
    [updateImages],
  )

  const clear = useCallback(() => {
    updateImages((current) => {
      revokeImages(current)
      return []
    })
  }, [updateImages])

  // ページを離れたら、共有を止めて画像を解放する。
  useEffect(() => {
    mountedRef.current = true
    return () => {
      mountedRef.current = false
      halt('user')
      revokeImages(imagesRef.current)
    }
  }, [halt])

  return { status, stopReason, error, images, stream, start, stop, remove, clear }
}
