import { useEffect, useId, useRef, useState } from 'react'
import { Camera, Download, Square, Trash2 } from 'lucide-react'
import { PageHeader } from '@/shared/ui'
import { Button } from '@/shared/ui/button'
import { isScreenCaptureSupported } from '../capture-session'
import { CapturedImageList } from '../components/CapturedImageList'
import { CapturePreview } from '../components/CapturePreview'
import { DriveSaveSection } from '../components/DriveSaveSection'
import { RegionSelector } from '../components/RegionSelector'
import { downloadBlob } from '../download'
import { useDriveClient } from '../drive/drive-context'
import { useAutoCapture } from '../hooks/use-auto-capture'
import type { StopReason } from '../hooks/use-auto-capture'
import { startTabCapture, type Arrow } from '../tab-capture'
import { createCaptureSound } from '../sound'
import type { CaptureSound } from '../sound'
import { createZip, zipFileName } from '../zip'

/** 自動で終えるまでの秒数の選択肢。 */
const IDLE_SECONDS_OPTIONS = [5, 10, 15, 30, 60]
const DEFAULT_IDLE_SECONDS = 10

const stopMessages: Record<StopReason, (idleSeconds: number) => string> = {
  limit: () => '指定した撮影枚数に達したため終了しました。',
  user: () => '停止しました。',
  'idle-timeout': (seconds) => `${seconds}秒間、画面が変わらなかったため終了しました。`,
  ended: () => '画面の共有が停止されたため終了しました。',
  error: () => '画面を取得できなくなったため終了しました。',
  resized: () => '映像の大きさが変わったため終了しました。範囲を指定し直してください。',
}

export function ScreenCapturePage() {
  const supported = isScreenCaptureSupported()
  const idleSelectId = useId()
  const driveClient = useDriveClient()
  const [automatic, setAutomatic] = useState(false)
  const [cropping, setCropping] = useState(false)
  const [direction, setDirection] = useState<Arrow>('ArrowRight')
  const [maxImages, setMaxImages] = useState(100)
  const [idleSeconds, setIdleSeconds] = useState(DEFAULT_IDLE_SECONDS)
  // 終了の文言は、記録したときの秒数で出す(終了後に選び直しても変わらないように)。
  const [recordedIdleSeconds, setRecordedIdleSeconds] = useState(DEFAULT_IDLE_SECONDS)
  const [zipping, setZipping] = useState(false)
  const [soundEnabled, setSoundEnabled] = useState(true)
  const soundRef = useRef<CaptureSound | null>(null)

  const capture = useAutoCapture({
    startSession: automatic ? (signal) => startTabCapture(direction, signal, cropping) : undefined,
    maxImages,
    selectRegion: automatic && cropping,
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
    statusMessage = automatic
      ? `30秒以内に対象タブで拡張機能をクリックしてください。${
          cropping
            ? 'クリックしたら、そのタブの上でドラッグして範囲を指定します。選択枠が出ない場合は、この画面に戻って指定します。'
            : ''
        }`
      : '共有する画面を選んでください。'
  } else if (capture.status === 'selecting') {
    statusMessage = '範囲を指定して「この範囲で記録開始」を押してください。'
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
            {automatic ? (
              '開始後、撮影したいタブで Chrome 拡張機能「Ontology 自動ページ送り」をクリックしてください。撮影ごとに矢印キーを1回送ります。拡張機能をもう一度クリックすると停止します。'
            ) : (
              <>
                開始してウィンドウを選んだら、対象のアプリに切り替えて矢印キーでページを進めてください。
                スライドショー(全画面)にすると、スライドだけが写ります。
              </>
            )}
          </p>
        </div>

        {supported && (
          <fieldset disabled={busy} className="flex flex-wrap items-center gap-4 text-sm">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={automatic}
                onChange={(e) => setAutomatic(e.target.checked)}
                className="size-4 accent-primary"
              />
              自動ページ送り（Chrome 拡張機能）
            </label>
            {automatic && (
              <>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={cropping}
                    onChange={(e) => setCropping(e.target.checked)}
                    className="size-4 accent-primary"
                  />
                  範囲を指定して撮影
                </label>
                <label>
                  送信キー{' '}
                  <select
                    className="h-9 rounded-md border bg-background px-2"
                    value={direction}
                    onChange={(e) => setDirection(e.target.value as Arrow)}
                  >
                    <option value="ArrowRight">→ 右矢印</option>
                    <option value="ArrowLeft">← 左矢印</option>
                  </select>
                </label>
                <label>
                  最大撮影枚数{' '}
                  <select
                    className="h-9 rounded-md border bg-background px-2"
                    value={maxImages}
                    onChange={(e) => setMaxImages(Number(e.target.value))}
                  >
                    {[2, 5, 10, 30, 50, 100, 200, 500].map((n) => (
                      <option key={n} value={n}>
                        {n}枚
                      </option>
                    ))}
                  </select>
                </label>
              </>
            )}
          </fieldset>
        )}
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
            {recording || (automatic && busy) ? (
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
            {automatic && capture.stopReason === null
              ? '接続できませんでした。拡張機能のインストール、接続許可、対象タブを確認してください。'
              : capture.error}
          </p>
        )}
        {capture.still !== null ? (
          <RegionSelector
            key={`${capture.still.width}x${capture.still.height}`}
            still={capture.still}
            onConfirm={capture.confirmRegion}
          />
        ) : (
          capture.stream !== null && <CapturePreview stream={capture.stream} />
        )}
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
