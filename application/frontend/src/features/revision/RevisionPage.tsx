import { useEffect, useRef, useState } from 'react'
import { Download, FileUp, History, Save, Sparkles, Trash2 } from 'lucide-react'
import { ApiError, useApiClient } from '@/api'
import { loadConfig } from '@/config'
import { PageHeader } from '@/shared/ui'
import { Button } from '@/shared/ui/button'
import { Comparison } from './Comparison'
import { append, defaultInstruction, key, load, readFile, revise, save } from './document'
import type { DocumentState } from './document'

export function RevisionPage() {
  const client = useApiClient()
  const [doc, setDoc] = useState(load)
  const [error, setError] = useState('')
  const [warning, setWarning] = useState('')
  const [busy, setBusy] = useState(false)
  const request = useRef<AbortController | null>(null)
  const input = useRef<HTMLInputElement>(null)
  useEffect(() => () => request.current?.abort(), [])

  function update(next: DocumentState | null) {
    setDoc(next)
    try {
      if (next) sessionStorage.setItem(key, JSON.stringify(next))
      else sessionStorage.removeItem(key)
      setWarning('')
    } catch {
      setWarning('タブ内の保存に失敗しました。再読み込み前にダウンロードしてください。')
    }
  }
  function clear() {
    if (doc && !window.confirm('本文、修正指示、すべての履歴を削除しますか？')) return
    request.current?.abort()
    setBusy(false)
    setError('')
    update(null)
  }
  async function open(file: File) {
    if (busy || doc) return
    setBusy(true)
    setError('')
    const controller = new AbortController()
    request.current = controller
    try {
      const text = await readFile(file)
      if (!controller.signal.aborted)
        update({
          name: file.name,
          versions: [{ label: '原文', text }],
          base: 0,
          draft: text,
          instruction: defaultInstruction,
        })
    } catch {
      if (!controller.signal.aborted)
        setError('空でない UTF-8 または Shift_JIS のテキストを選んでください。')
    } finally {
      if (!controller.signal.aborted) setBusy(false)
    }
  }
  async function run() {
    if (!doc || busy) return
    const current = save(doc)
    update(current)
    setBusy(true)
    setError('')
    const controller = new AbortController()
    request.current = controller
    try {
      const text = await revise(client, current, controller.signal)
      if (!controller.signal.aborted) update(append(current, text, 'AI修正'))
    } catch (e) {
      if (!controller.signal.aborted)
        setError(
          e instanceof ApiError ? e.message : 'AI修正に失敗しました。本文は変更されていません。',
        )
    } finally {
      if (!controller.signal.aborted) setBusy(false)
    }
  }
  function download() {
    if (!doc) return
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob([doc.draft], { type: 'text/plain;charset=utf-8' }))
    link.download = doc.name.replace(/\.txt$/i, '') + '_校正済み.txt'
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 1000)
  }
  const baseText = doc?.versions[doc.base]?.text ?? ''
  const dirty = doc && doc.draft !== doc.versions.at(-1)?.text
  return (
    <div className="space-y-6">
      <PageHeader
        title="テキスト校正"
        description="原文と変更箇所を見比べながら、文章を整えます。履歴はこのタブ内でログアウトまで保持します。"
      />
      {error && (
        <p role="alert" className="text-destructive">
          {error}
        </p>
      )}
      {warning && <p role="alert">{warning}</p>}
      {!doc ? (
        <div
          className="flex flex-col items-center gap-4 rounded-2xl border-2 border-dashed bg-muted/25 py-20"
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault()
            const file = e.dataTransfer.files[0]
            if (file) void open(file)
          }}
        >
          <FileUp className="size-10 text-primary" />
          <p>テキストファイルをドロップ</p>
          <Button disabled={busy} onClick={() => input.current?.click()}>
            ファイルを選択
          </Button>
          <input
            hidden
            ref={input}
            type="file"
            accept=".txt,text/plain"
            onChange={(e) => {
              const file = e.target.files?.[0]
              e.target.value = ''
              if (file) void open(file)
            }}
          />
          <span className="text-sm text-muted-foreground">.txt · UTF-8 / Shift_JIS</span>
        </div>
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <strong className="mr-auto truncate">{doc.name}</strong>
            <Button variant="outline" onClick={download}>
              <Download />
              ダウンロード
            </Button>
            <Button variant="ghost" onClick={clear}>
              <Trash2 />
              クリア
            </Button>
          </div>
          <div className="space-y-3 rounded-xl border bg-card p-4">
            <label className="block text-sm font-medium">
              修正指示
              <textarea
                className="mt-2 block w-full rounded-lg border bg-background p-3"
                disabled={busy}
                maxLength={500}
                value={doc.instruction}
                onChange={(e) => update({ ...doc, instruction: e.target.value })}
              />
            </label>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-xs text-muted-foreground">
                {loadConfig().apiMode === 'mock'
                  ? 'モック環境では相槌の削除のみを試せます。'
                  : '実行すると現在の本文と指示を Gemini に送信します。'}
              </p>
              <Button onClick={run} disabled={busy || !doc.draft.trim() || !doc.instruction.trim()}>
                <Sparkles />
                {busy ? '修正中…' : doc.versions.length > 1 ? 'AIで再修正' : 'AIで修正'}
              </Button>
            </div>
          </div>
          <div className="overflow-hidden rounded-xl border bg-card">
            <div className="flex flex-wrap items-center gap-3 p-3 text-sm">
              <History className="size-4" />
              <label>
                比較元
                <select
                  className="ml-2 rounded-md border bg-background p-2"
                  disabled={busy}
                  value={doc.base}
                  onChange={(e) => update({ ...doc, base: Number(e.target.value) })}
                >
                  {doc.versions.map((v, i) => (
                    <option key={i} value={i}>
                      v{i} · {v.label}
                    </option>
                  ))}
                </select>
              </label>
              <Button
                variant="outline"
                disabled={busy || doc.draft === baseText}
                onClick={() => update(append(save(doc), baseText, 'v' + doc.base + ' から復元'))}
              >
                この版に戻す
              </Button>
              <span className="ml-auto">
                v{doc.versions.length - 1}
                {dirty ? ' · 編集中' : ''}
              </span>
              <Button variant="outline" disabled={busy || !dirty} onClick={() => update(save(doc))}>
                <Save />
                版を保存
              </Button>
            </div>
            <Comparison
              before={baseText}
              after={doc.draft}
              locked={busy}
              edit={(draft) => update({ ...doc, draft })}
            />
          </div>
        </>
      )}
    </div>
  )
}
