import { useState, useEffect, lazy, Suspense } from 'react'
import { downloadText } from '@/shared/lib/download-text'
import { Button } from '@/shared/ui/button'
import { readBook, saveVersion, VersionConflict, type DocumentState, type Book } from './versions'

const Comparison = lazy(() => import('./Comparison').then((m) => ({ default: m.Comparison })))

export function Editor({
  owner,
  document,
  onSave,
  onDirty,
  locked,
}: {
  owner: string
  document: DocumentState
  onSave: (book: Book) => void
  onDirty: (dirty: boolean) => void
  locked: boolean
}) {
  const [doc, setDoc] = useState(document)
  const [draft, setDraft] = useState(doc.markdown)
  const [generation, setGeneration] = useState(0)
  const [initial, setInitial] = useState(doc.markdown)
  const [preview, setPreview] = useState<{ version: number; text: string } | null>(null)
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const { book } = doc
  const latest = book.history.length
  const dirty = draft !== doc.markdown

  useEffect(() => {
    onDirty(dirty || pending || !latest)
  }, [onDirty, dirty, pending, latest])
  async function show(version: number) {
    setPending(true)
    setError('')
    try {
      const past = await readBook(owner, book.id, version)
      setPreview({ version, text: past.markdown })
    } catch {
      setError('履歴を読み込めませんでした。')
    } finally {
      setPending(false)
    }
  }

  async function save(restore?: typeof preview) {
    if (restore && dirty && !window.confirm('未保存の編集を破棄し、選択した版を最新版にしますか？'))
      return
    setPending(true)
    setError('')
    const markdown = restore?.text ?? draft
    try {
      const next = await saveVersion(owner, { ...doc, markdown }, restore?.version)
      setDoc({ ...doc, book: next, markdown })
      if (restore) {
        setInitial(markdown)
        setGeneration((g) => g + 1)
        setDraft(markdown)
      }
      setPreview(null)
      onSave(next)
    } catch (e) {
      setError(
        e instanceof VersionConflict
          ? '履歴が更新または削除されました。編集内容をダウンロードしてから、保存した書籍を開き直してください。'
          : '保存できませんでした。ブラウザの空き容量と設定を確認してください。',
      )
    } finally {
      setPending(false)
    }
  }
  return (
    <section className="space-y-3 rounded-xl border bg-card p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-semibold break-all">{book.name}</h2>
          <p role="status" className="text-sm text-muted-foreground">
            {latest ? '最新版 v' + latest : 'このブラウザに未保存'} {dirty && '・未保存の変更あり'}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" onClick={() => downloadText(draft, book.name)}>
            Markdownをダウンロード
          </Button>
          <Button
            disabled={pending || locked || (!dirty && latest > 0)}
            onClick={() => void save()}
          >
            保存
          </Button>
        </div>
      </div>
      {error && (
        <p role="alert" className="text-destructive">
          {error}
        </p>
      )}
      {latest > 0 && (
        <details className="rounded-lg bg-muted p-3 text-sm">
          <summary className="cursor-pointer font-medium">バージョン履歴（{latest}）</summary>
          <div className="mt-3 grid gap-3 md:grid-cols-[16rem_1fr]">
            <div className="max-h-64 overflow-y-auto">
              {book.history
                .map(({ saved, restoredFrom }, i) => (
                  <button
                    key={i}
                    disabled={pending || locked}
                    aria-pressed={preview?.version === i + 1}
                    className="block w-full rounded-md p-2 text-left hover:bg-background aria-pressed:bg-background"
                    onClick={() => void show(i + 1)}
                  >
                    <strong>v{i + 1}</strong> {i + 1 === latest ? '最新 ' : ''}
                    {restoredFrom ? 'v' + restoredFrom + ' から復元' : i ? '手動保存' : '変換時'}
                    <span className="block text-xs text-muted-foreground">
                      {new Date(saved).toLocaleString('ja-JP')}
                    </span>
                  </button>
                ))
                .reverse()}
            </div>
            {preview ? (
              <div className="min-w-0 space-y-2">
                <pre className="max-h-52 overflow-auto rounded bg-background p-3 break-all whitespace-pre-wrap">
                  {preview.text}
                </pre>
                {preview.version !== latest && (
                  <Button disabled={pending || locked} onClick={() => void save(preview)}>
                    v{preview.version} を最新版にする
                  </Button>
                )}
              </div>
            ) : (
              <p>版を選ぶと内容を確認できます。</p>
            )}
          </div>
        </details>
      )}
      <Suspense fallback={<p>差分を読み込み中…</p>}>
        <div inert={pending || locked}>
          <Comparison
            key={generation}
            original={doc.original}
            initial={initial}
            onEdit={setDraft}
          />
        </div>
      </Suspense>
      <details>
        <summary className="cursor-pointer">Markdownプレビュー</summary>
        <pre className="max-h-96 overflow-auto p-3 break-all whitespace-pre-wrap">{draft}</pre>
      </details>
    </section>
  )
}
