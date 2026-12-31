import { Download, FileText, LoaderCircle, Upload, X } from 'lucide-react'
import { useRef, useState } from 'react'
import { ApiError, useApiClient } from '@/api'
import { downloadText } from '@/shared/lib/download-text'
import { PageHeader } from '@/shared/ui'
import { Button } from '@/shared/ui/button'

interface Conversion {
  status: 'success' | 'review_required'
  file_name: string
  markdown: string | null
  chapters: { id: number; title: string; start_line: number; end_line: number }[]
  warnings: string[]
  archived: boolean
  candidate_count: number
  llm_calls: number
}

function Result({ result }: { result: Conversion }) {
  const { markdown, chapters, warnings, archived } = result
  return (
    <section className="space-y-4 rounded-xl border bg-card p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div role="status">
          <h2 className="text-lg font-semibold">
            {result.status === 'success' ? '変換が完了しました' : '確認が必要です'}
          </h2>
          <p className="text-sm text-muted-foreground">
            候補 {result.candidate_count} 件 ・ 採用 {chapters.length} 件
            {markdown && result.llm_calls > 0 && ' ・ 原文保持を検証済み'}
            {archived && ' ・ Cloud Storageに保存済み'}
          </p>
        </div>
        {markdown && (
          <Button onClick={() => downloadText(markdown, result.file_name)}>
            <Download />
            Markdownをダウンロード
          </Button>
        )}
      </div>
      {warnings.length > 0 && (
        <ul className="list-inside list-disc rounded-lg bg-muted p-4 text-sm">
          {warnings.map((warning, i) => (
            <li key={i}>{warning}</li>
          ))}
        </ul>
      )}
      {markdown && (
        <>
          <h3 className="font-medium">章構成</h3>
          <ol className="max-h-80 divide-y overflow-auto">
            {chapters.map((c) => (
              <li key={c.id} className="flex items-baseline justify-between gap-4 py-2 text-sm">
                <span className="break-all">{c.title}</span>
                <span className="shrink-0 text-muted-foreground">
                  {c.start_line}
                  {c.end_line !== c.start_line && '〜' + c.end_line}行目
                </span>
              </li>
            ))}
          </ol>
          <details>
            <summary className="cursor-pointer font-medium">Markdownプレビュー</summary>
            <pre className="mt-3 max-h-96 overflow-auto rounded-lg bg-muted p-4 text-sm break-all whitespace-pre-wrap">
              {markdown}
            </pre>
          </details>
        </>
      )}
    </section>
  )
}

export function MarkdownConversionPage() {
  const client = useApiClient()
  const input = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<Conversion | null>(null)
  const [dragging, setDragging] = useState(false)

  function select(files: FileList | null) {
    if (busy) return
    setResult(null)
    setError('')
    setFile(null)
    if (!files) return
    const next = files[0]
    if (!next || files.length !== 1 || !next.name.toLowerCase().endsWith('.txt'))
      setError('.txt ファイルを1つ選択してください。')
    else if (!next.size) setError('ファイルが空です。')
    else if (next.size > 5 * 1024 * 1024) setError('ファイルは5 MiB以下にしてください。')
    else setFile(next)
  }

  async function convert() {
    if (!file || busy) return
    setBusy(true)
    setError('')
    const form = new FormData()
    form.append('file', file)
    try {
      setResult(await client.postForm<Conversion>('/api/v1/markdown-conversions', form))
    } catch (e) {
      setError(
        e instanceof ApiError ? e.message : '変換できませんでした。通信状況を確認してください。',
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Markdown変換"
        description="書籍テキストの章見出しに「## 」を付け、Markdownファイルを作成します。"
      />
      <div className="space-y-4 rounded-xl border bg-card p-5">
        <input
          type="file"
          hidden
          ref={input}
          disabled={busy}
          aria-label="書籍テキスト"
          accept=".txt"
          onChange={(e) => {
            select(e.target.files)
            e.target.value = ''
          }}
        />
        <div
          onDragOver={(e) => {
            e.preventDefault()
            if (!busy) setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault()
            setDragging(false)
            select(e.dataTransfer.files)
          }}
          className={`flex flex-col items-center gap-3 rounded-lg border-2 border-dashed px-4 py-8 text-center ${dragging ? 'border-primary bg-accent' : 'border-border'}`}
        >
          {file ? (
            <>
              <FileText className="size-8 text-primary" />
              <p className="break-all font-medium">{file.name}</p>
              <Button variant="outline" disabled={busy} onClick={() => select(null)}>
                <X />
                選択を解除
              </Button>
            </>
          ) : (
            <>
              <Upload className="size-8 text-muted-foreground" />
              <p className="font-medium">テキストファイルをドラッグ＆ドロップ</p>
              <Button variant="outline" onClick={() => input.current?.click()}>
                ファイルを選択
              </Button>
            </>
          )}
          <span className="text-xs text-muted-foreground">
            .txt ・ UTF-8 ・ 5 MiB以下 ・ 1冊ずつ
          </span>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <p className="text-sm text-muted-foreground">
            章候補と前後の抜粋をGeminiに送信します。
            <br />
            変換後の全文はCloud Storageに保存します。
          </p>
          {result ? (
            <Button variant="outline" onClick={() => select(null)}>
              別のファイルを変換
            </Button>
          ) : (
            <Button disabled={!file || busy} onClick={() => void convert()}>
              {busy ? (
                <>
                  <LoaderCircle className="animate-spin" />
                  変換中…
                </>
              ) : (
                'Markdownに変換する'
              )}
            </Button>
          )}
        </div>
        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}
      </div>
      {result && <Result result={result} />}
    </div>
  )
}
