import { Download, Play, RotateCcw, Square, Trash2 } from 'lucide-react'
import { useContext, useState } from 'react'
import { useApiClient } from '@/api'
import { PageHeader } from '@/shared/ui'
import { Button } from '@/shared/ui/button'
import { ImageDropzone } from '../components/ImageDropzone'
import { ImageList } from '../components/ImageList'
import { Screenshot } from '../components/Screenshot'
import { useTranscription } from '../hooks/use-transcription'
import { estimateCost } from '../lib/estimate-cost'
import { TranscriptionPersistenceContext } from '../lib/persistence-context'
import type { TranscriptFormat } from '../types'

const MAX_SHOWN_REJECTIONS = 10

export function TranscriptionPage() {
  const client = useApiClient()
  const persistence = useContext(TranscriptionPersistenceContext)
  const store = persistence?.resultStore ?? null
  const t = useTranscription({ client, store })
  const [format, setFormat] = useState<TranscriptFormat>('text')
  const total = t.items.length
  const finished = t.counts.done + t.counts.failed

  const confirmCost = (count: number) =>
    window.confirm(
      `${count} 枚を文字起こしします。概算の料金は ${estimateCost(count)} (USD) です。続けますか?`,
    )

  const onStart = () => {
    if (confirmCost(t.counts.waiting)) {
      void t.start()
    }
  }

  const onRetry = () => {
    if (confirmCost(t.counts.failed)) {
      void t.retryFailed()
    }
  }

  const onSave = () =>
    t.saveTranscript(
      (count) =>
        window.confirm(
          `${count} 枚が文字起こしできていません。その位置に「認識失敗」の印を入れて保存しますか?`,
        ),
      format,
    )

  return (
    <div className="space-y-6">
      <PageHeader
        title="文字起こし"
        description="本のスクリーンショットを文字起こしし、ページ順に連結したテキストとして保存します。"
      />

      <section className="space-y-2 text-sm" aria-label="ブラウザ保存">
        <label className="flex items-center gap-2">
          <input
            type="checkbox"
            checked={!!store}
            disabled={
              t.running || t.restoring || !persistence || (!store && !globalThis.crypto?.subtle)
            }
            onChange={(event) => persistence?.setPersistence(event.target.checked)}
          />
          文字起こし結果をこのブラウザに一時保存する
        </label>
        <p className="text-muted-foreground">
          保存は最長1時間です。オフにするかログアウトすると削除します。共用端末ではオフのままご利用ください。オフでもサーバーには認識結果と整形済み本文が保存されます。
        </p>
        {store && (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            disabled={t.running || t.restoring}
            onClick={() => void t.clearStored()}
          >
            <Trash2 /> ブラウザに保存した結果を削除
          </Button>
        )}
        {persistence?.cleanupFailed && (
          <p role="alert">
            保存結果を削除できませんでした。古いタブを閉じ、必要に応じてサイトデータを削除してください。
          </p>
        )}
      </section>
      <Screenshot addFiles={t.addFiles} count={total} disabled={t.running || t.restoring} />
      <ImageDropzone onFiles={(files) => void t.addFiles(files)} />

      {t.rejected.length > 0 && (
        <div role="alert" className="rounded-lg border border-destructive/40 p-3 text-sm">
          <p className="font-medium text-destructive">
            {t.rejected.length} 件を追加できませんでした
          </p>
          <ul className="mt-1 list-disc pl-5 text-muted-foreground">
            {t.rejected.slice(0, MAX_SHOWN_REJECTIONS).map((file, index) => (
              <li key={`${file.name}-${index}`}>
                {file.name}: {file.reason}
              </li>
            ))}
            {t.rejected.length > MAX_SHOWN_REJECTIONS && (
              <li>ほか {t.rejected.length - MAX_SHOWN_REJECTIONS} 件</li>
            )}
          </ul>
        </div>
      )}

      {t.restoring && <p role="status">保存済みの結果を確認しています。</p>}
      {t.running && (
        <p role="status" className="rounded-lg border border-primary/40 bg-primary/5 p-3 text-sm">
          処理中はタブやブラウザを閉じないでください。閉じると、処理中の分が失われます。
        </p>
      )}
      {t.storageFailed && (
        <p role="status" className="rounded-lg border p-3 text-sm text-muted-foreground">
          ブラウザへの保存、復元、または削除に失敗しました。必要に応じてサイトデータを削除してください。
        </p>
      )}

      {total > 0 && (
        <section className="space-y-3" aria-label="処理の状況">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm" aria-live="polite">
              {total} 枚中 {finished} 枚を処理済み(完了 {t.counts.done}、失敗 {t.counts.failed}、
              待機 {t.counts.waiting + t.counts.processing})
            </p>
            <div className="flex flex-wrap gap-2">
              {t.running ? (
                <Button type="button" variant="outline" onClick={t.stop}>
                  <Square /> 中止
                </Button>
              ) : (
                <Button
                  type="button"
                  disabled={t.restoring || t.counts.waiting === 0}
                  onClick={onStart}
                >
                  <Play /> 文字起こしを開始
                </Button>
              )}
              <Button
                type="button"
                variant="outline"
                disabled={t.running || t.counts.failed === 0}
                onClick={onRetry}
              >
                <RotateCcw /> 失敗した画像を再試行
              </Button>
              <label className="flex items-center gap-2 text-sm">
                保存形式
                <select
                  className="h-9 rounded-md border bg-background px-2 text-sm"
                  value={format}
                  disabled={t.saving}
                  onChange={(event) => setFormat(event.target.value as TranscriptFormat)}
                >
                  <option value="text">テキスト (.txt)</option>
                  <option value="markdown">Markdown (.md)</option>
                </select>
              </label>
              <Button
                type="button"
                variant="secondary"
                disabled={t.running || t.saving || t.counts.done === 0}
                onClick={() => void onSave()}
              >
                <Download /> ファイルを保存
              </Button>
            </div>
          </div>
          <progress
            className="h-2 w-full overflow-hidden rounded-full [&::-moz-progress-bar]:bg-primary [&::-webkit-progress-bar]:bg-muted [&::-webkit-progress-value]:bg-primary"
            value={finished}
            max={total}
            aria-label="進捗"
          />
          {t.saveError !== null && (
            <p role="alert" className="text-sm text-destructive">
              保存できませんでした: {t.saveError}
            </p>
          )}
          <ImageList items={t.items} onMove={t.move} />
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="ghost"
              size="sm"
              disabled={t.running || t.restoring}
              onClick={t.clearList}
            >
              <Trash2 /> 一覧をクリア
            </Button>
          </div>
        </section>
      )}
    </div>
  )
}
