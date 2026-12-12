import { useEffect, useId, useRef, useState } from 'react'
import { Camera, Download, Square, Trash2 } from 'lucide-react'
import { PageHeader } from '@/shared/ui'
import { Button } from '@/shared/ui/button'
import { isScreenCaptureSupported } from '../capture-session'
import { CapturedImageList } from '../components/CapturedImageList'
import { CapturePreview } from '../components/CapturePreview'
import { DriveSaveSection } from '../components/DriveSaveSection'
import { downloadBlob } from '../download'
import { useDriveClient } from '../drive/drive-context'
import { useAutoCapture } from '../hooks/use-auto-capture'
import type { StopReason } from '../hooks/use-auto-capture'
import { createCaptureSound } from '../sound'
import type { CaptureSound } from '../sound'
import { createZip, zipFileName } from '../zip'

/** 自動で終えるまでの秒数の選択肢。 */
const IDLE_SECONDS_OPTIONS = [5, 10, 15, 30, 60]
const DEFAULT_IDLE_SECONDS = 10

const stopMessages: Record<StopReason, (idleSeconds: number) => string> = {
  user: () => '停止しました。',
  'idle-timeout': (seconds) => `${seconds}秒間、画面が変わらなかったため終了しました。`,
  ended: () => '画面の共有が停止されたため終了しました。',
  error: () => '画面を取得できなくなったため終了しました。',
}

export function ScreenCapturePage() {
  const supported = isScreenCaptureSupported()
  const idleSelectId = useId()
  const driveClient = useDriveClient()
  const [idleSeconds, setIdleSeconds] = useState(DEFAULT_IDLE_SECONDS)
  // 終了の文言は、記録したときの秒数で出す(終了後に選び直しても変わらないように)。
  const [recordedIdleSeconds, setRecordedIdleSeconds] = useState(DEFAULT_IDLE_SECONDS)
  const [zipping, setZipping] = useState(false)
  const [soundEnabled, setSoundEnabled] = useState(true)
  const soundRef = useRef<CaptureSound | null>(null)

  const capture = useAutoCapture({
    idleTimeoutMs: idleSeconds * 1000,
    onCaptured: () => {
      if (soundEnabled) soundRef.current?.capture()
    },
    onStopped: (reason) => {
      // 停止ボタンや共有の停止は利用者自身の操作なので、鳴らさない。
      if (soundEnabled && reason === 'idle-timeout') soundRef.current?.finish()
    },
  })
  const recording = capture.status === 'recording'
  const busy = capture.status !== 'idle'

  // 音の準備は、ブラウザに止められないよう、クリックなどの操作の中で行う。
  const prepareSound = () => {
    soundRef.current ??= createCaptureSound()
  }

  useEffect(
    () => () => {
      soundRef.current?.close()
      soundRef.current = null
    },
    [],
  )

  const start = () => {
    setRecordedIdleSeconds(idleSeconds)
    if (soundEnabled) prepareSound()
    void capture.start()
  }

  const toggleSound = (enabled: boolean) => {
    setSoundEnabled(enabled)
    if (enabled) prepareSound()
  }

  const downloadZip = async () => {
    setZipping(true)
    try {
      const zip = await createZip(capture.images.map((image) => image.blob))
      downloadBlob(zip, zipFileName(new Date()))
    } finally {
      setZipping(false)
    }
  }

  let statusMessage = ''
  if (capture.status === 'starting') {
    statusMessage = '共有する画面を選んでください。'
  } else if (recording) {
    statusMessage = `記録中です。画面が変わって落ち着くたびに撮影します。${recordedIdleSeconds}秒間変化がなければ終了します。`
  } else if (capture.stopReason !== null) {
    statusMessage = stopMessages[capture.stopReason](recordedIdleSeconds)
  }

  return (
    <div className="space-y-8">
      <PageHeader
        title="画面キャプチャ"
        description="PowerPoint などのウィンドウを共有し、画面が切り替わるたびに自動で撮影します。"
      />

      <section className="space-y-4 rounded-xl border bg-card p-6 shadow-xs">
        <div className="space-y-1">
          <h2 className="font-medium">記録</h2>
          <p className="text-sm text-muted-foreground">
            開始してウィンドウを選んだら、対象のアプリに切り替えて矢印キーでページを進めてください。
            スライドショー(全画面)にすると、スライドだけが写ります。
          </p>
        </div>

        {!supported ? (
          <p role="alert" className="text-sm text-destructive">
            このブラウザでは使えません。パソコンの Chrome または Edge で開いてください。
          </p>
        ) : (
          <div className="flex flex-wrap items-center gap-3">
            <label htmlFor={idleSelectId} className="text-sm">
              自動で終了するまで
            </label>
            <select
              id={idleSelectId}
              value={idleSeconds}
              disabled={busy}
              onChange={(event) => setIdleSeconds(Number(event.target.value))}
              className="h-9 rounded-md border bg-background px-2 text-sm disabled:opacity-50"
            >
              {IDLE_SECONDS_OPTIONS.map((seconds) => (
                <option key={seconds} value={seconds}>
                  {seconds}秒
                </option>
              ))}
            </select>
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={soundEnabled}
                onChange={(event) => toggleSound(event.target.checked)}
                className="size-4 accent-primary"
              />
              撮影時に音を鳴らす
            </label>
            {recording ? (
              <Button variant="destructive" onClick={capture.stop}>
                <Square />
                停止
              </Button>
            ) : (
              <Button onClick={start} disabled={busy}>
                <Camera />
                開始
              </Button>
            )}
          </div>
        )}

        <p role="status" className="text-sm text-muted-foreground empty:hidden">
          {statusMessage}
        </p>
        {capture.error !== null && (
          <p role="alert" className="text-sm text-destructive">
            {capture.error}
          </p>
        )}
        {capture.stream !== null && <CapturePreview stream={capture.stream} />}
      </section>

      <section className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-medium">撮影した画像({capture.images.length}枚)</h2>
          <div className="flex gap-2">
            <Button
              variant="outline"
              onClick={capture.clear}
              disabled={capture.images.length === 0}
            >
              <Trash2 />
              すべて削除
            </Button>
            <Button
              onClick={() => void downloadZip()}
              disabled={capture.images.length === 0 || zipping}
            >
              <Download />
              ZIP でダウンロード
            </Button>
          </div>
        </div>
        {driveClient !== null && <DriveSaveSection client={driveClient} images={capture.images} />}
        <CapturedImageList images={capture.images} onRemove={capture.remove} />
      </section>
    </div>
  )
}
