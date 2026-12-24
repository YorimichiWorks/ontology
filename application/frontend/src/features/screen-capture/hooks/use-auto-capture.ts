import { useCallback, useEffect, useRef, useState } from 'react'
import { AutoCaptureDetector } from '../auto-capture-detector'
import { startDisplayCapture } from '../capture-session'
import { isSameFrame } from '../frame-diff'
import { FrameSizeChangedError, toTabRegion, type Region } from '../region'
import { startTicker as startWorkerTicker } from '../ticker'
import type { StopTicker } from '../ticker'
import type { CapturedImage, CaptureFrame, CaptureSession, Still, Thumbnail } from '../types'

/** 画面を確かめる間隔。短いほど切り替えに早く気づくが、CPU を使う。 */
export const CAPTURE_INTERVAL_MS = 300

export type CaptureStatus = 'idle' | 'starting' | 'selecting' | 'recording'

/**
 * 記録が終わった理由。`user` は停止ボタン、`ended` はブラウザ側での共有の停止、
 * `resized` は範囲を指定したあとに映像の大きさが変わったこと。
 */
export type StopReason = 'user' | 'idle-timeout' | 'ended' | 'error' | 'limit' | 'resized'

export interface AutoCaptureOptions {
  /** 最後の変化からこの時間、画面が変わらなければ終える。 */
  idleTimeoutMs: number
  intervalMs?: number
  maxImages?: number
  /** 記録を始める前に、撮影する範囲を選んでもらう。 */
  selectRegion?: boolean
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
  region?: Region
  detector: AutoCaptureDetector
  now: () => number
  /** この記録がまだ続いているか。 */
  isCurrent: () => boolean
  maxImages: number
  onLimit: () => void
  onDetected: () => void
  onCapture: (blob: Blob, thumbnail: Thumbnail) => void
  onIdleTimeout: () => void
  onError: (error: unknown) => void
}

/** タイマーの合図ごとに呼ぶ、1回分の処理を作る。フレームを取り出し、判定に応じて撮るか終える。 */
function createTick({
  session,
  region,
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
      frame = await session.grab(region)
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
    } catch (error) {
      if (!isCurrent()) return
      onError(error)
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
  selectRegion = false,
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
  const [still, setStill] = useState<Still | null>(null)
  // 範囲の確定後に記録を始める処理。選択中でなければ null。
  const confirmRef = useRef<((region: Region) => Promise<void>) | null>(null)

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
    confirmRef.current = null
    if (!mountedRef.current) return
    setStream(null)
    setStill(null)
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
    const running: Running = { token, session, stopTicker: () => {} }
    runningRef.current = running

    const fail = (e: unknown) => {
      if (e instanceof FrameSizeChangedError) return halt('resized')
      setError('画面を取得できませんでした。')
      halt('error')
    }
    const record = (region?: Region) => {
      const tick = createTick({
        session,
        region,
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
        onError: fail,
      })
      running.stopTicker = startTicker(intervalMs, () => void tick())
      setStill(null)
      setStatus('recording')
    }

    session.onEnded(() => {
      if (isCurrent()) halt('ended')
    })
    setStream(session.stream)
    if (!selectRegion) return record()

    const grabStill = async (): Promise<Still> => {
      const frame = await session.grab()
      try {
        const { width, height } = frame
        return { blob: await frame.toPng(), width, height }
      } finally {
        frame.close()
      }
    }
    try {
      // 対象タブの上で範囲を選んであれば、そのまま記録を始める。
      if (session.area) {
        const frame = await session.grab()
        frame.close()
        if (!isCurrent()) return
        const region = toTabRegion(session.area, frame.width, frame.height)
        if (region) return record(region)
      }
      const first = await grabStill()
      if (!isCurrent()) return
      let confirming = false
      confirmRef.current = async (region) => {
        if (confirming) return
        confirming = true
        try {
          // 選んでいる間に映像の大きさが変わった場合は、静止画を撮り直して選び直してもらう。
          const latest = await grabStill()
          if (!isCurrent()) return
          if (latest.width !== region.sourceWidth || latest.height !== region.sourceHeight) {
            setStill(latest)
            return
          }
          confirmRef.current = null
          record(region)
        } catch (e) {
          if (isCurrent()) fail(e)
        } finally {
          confirming = false
        }
      }
      setStill(first)
      setStatus('selecting')
    } catch (e) {
      if (isCurrent()) fail(e)
    }
  }, [
    halt,
    maxImages,
    selectRegion,
    idleTimeoutMs,
    intervalMs,
    now,
    startSession,
    startTicker,
    updateImages,
  ])

  const confirmRegion = useCallback((region: Region) => void confirmRef.current?.(region), [])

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

  return {
    status,
    stopReason,
    error,
    images,
    stream,
    still,
    start,
    confirmRegion,
    stop,
    remove,
    clear,
  }
}
