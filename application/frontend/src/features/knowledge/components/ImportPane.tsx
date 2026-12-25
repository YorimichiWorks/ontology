import { LoaderCircle } from 'lucide-react'
import { useId, useRef, useState } from 'react'
import type { ChangeEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { Button } from '@/shared/ui/button'
import { Input } from '@/shared/ui/input'
import { useImportKnowledge } from '../hooks/use-details'
import { toErrorMessage } from '../lib/format'
import { LIMITS } from '../lib/limits'
import { parseBatch } from '../lib/parse-batch'
import { detailPath, listPath } from '../lib/paths'
import type { BatchInput, BatchResult } from '../types'
import { ErrorMessage } from './ErrorMessage'

const EXAMPLE = `{
  "sources": [
    { "key": "s1", "title": "睡眠の本", "kind": "book", "url": "https://example.com" }
  ],
  "notes": [
    {
      "key": "n1",
      "title": "睡眠は記憶を定着させる",
      "kind": "主張",
      "body": "本文",
      "tags": ["睡眠"],
      "references": [{ "source_key": "s1", "location": "第1章" }],
      "related_note_keys": ["n2"]
    },
    { "key": "n2", "title": "復習は翌日がよい", "kind": "主張", "body": "本文" }
  ]
}`

const GROUPS = [
  { field: 'sources', type: 'source', label: '資料' },
  { field: 'notes', type: 'note', label: 'ノート' },
] as const

/** JSON ファイルから、資料とノートをまとめて作成する。内容を確認してから登録する。 */
export function ImportPane({ type }: { type: 'notes' | 'sources' }) {
  const { search } = useLocation()
  const navigate = useNavigate()
  const inputId = useId()
  const save = useImportKnowledge()
  const [batch, setBatch] = useState<BatchInput | null>(null)
  const [fileError, setFileError] = useState<string | null>(null)
  // 読み取り中に別のファイルが選ばれた場合は、古い結果を捨てる。
  const latest = useRef<File | undefined>(undefined)

  async function onChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    latest.current = file
    setBatch(null)
    setFileError(null)
    save.reset()
    if (file === undefined) {
      return
    }
    try {
      const parsed = parseBatch(await file.text())
      if (latest.current === file) {
        setBatch(parsed)
      }
    } catch (error) {
      if (latest.current === file) {
        setFileError(error instanceof Error ? error.message : 'ファイルを読み取れません。')
      }
    }
  }

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold">JSON から一括作成</h2>
      {save.data === undefined ? (
        <>
          <p className="text-sm text-muted-foreground">
            資料とノートを合わせて {LIMITS.batchItems} 件、1 MiB
            まで登録できます。1件でも問題があると、何も登録しません。
          </p>
          <div className="space-y-1">
            <label htmlFor={inputId} className="text-sm font-medium">
              JSON ファイル
            </label>
            <Input
              id={inputId}
              type="file"
              accept=".json,application/json"
              disabled={save.isPending}
              onChange={onChange}
            />
          </div>
          <details className="rounded-lg border p-3 text-sm">
            <summary className="cursor-pointer font-medium">JSON の書き方</summary>
            <ul className="my-2 list-disc space-y-1 pl-5 text-muted-foreground">
              <li>
                資料は title と kind、ノートは title、kind、body が必須です。ID は自動で付きます。
              </li>
              <li>同じファイル内の資料は source_key、ノートは related_note_keys で指します。</li>
              <li>登録済みの項目は、source_id と related_notes に ID を指定します。</li>
            </ul>
            <pre className="overflow-x-auto rounded-md bg-muted p-3 text-xs">{EXAMPLE}</pre>
          </details>
          {fileError !== null && <ErrorMessage message={fileError} />}
          {batch !== null && <Preview batch={batch} />}
          {save.error !== null && <ErrorMessage message={toErrorMessage(save.error)} />}
          <div className="flex gap-2">
            <Button
              type="button"
              disabled={batch === null || save.isPending}
              onClick={() => batch !== null && save.mutate(batch)}
            >
              {save.isPending && <LoaderCircle className="animate-spin" />}
              登録する
            </Button>
            <Button
              type="button"
              variant="outline"
              disabled={save.isPending}
              onClick={() => navigate(listPath(type, search))}
            >
              キャンセル
            </Button>
          </div>
        </>
      ) : (
        <Created result={save.data} search={search} />
      )}
    </div>
  )
}

/** 位置はエラーメッセージの sources[0] などと対応させるため、0 から数える。 */
function Preview({ batch }: { batch: BatchInput }) {
  return (
    <section aria-label="登録する内容" className="space-y-3">
      {GROUPS.map(({ field, label }) => {
        const items = batch[field] ?? []
        return (
          items.length > 0 && (
            <div key={field}>
              <h3 className="text-sm font-medium">
                {label} {items.length} 件
              </h3>
              <ul className="max-h-60 overflow-y-auto text-sm">
                {items.map((item, index) => (
                  <li key={index} className="truncate">
                    <span className="mr-2 text-xs text-muted-foreground">
                      {field}[{index}]
                    </span>
                    {item.title}
                  </li>
                ))}
              </ul>
            </div>
          )
        )
      })}
    </section>
  )
}

function Created({ result, search }: { result: BatchResult; search: string }) {
  return (
    <section aria-label="登録結果" className="space-y-3">
      <p role="status" className="text-sm">
        資料 {result.sources.length} 件、ノート {result.notes.length} 件を登録しました。
      </p>
      {GROUPS.map(({ field, type, label }) => {
        const items = result[field]
        return (
          items.length > 0 && (
            <div key={field}>
              <h3 className="text-sm font-medium">{label}</h3>
              <ul className="space-y-1 text-sm">
                {items.map((item) => (
                  <li key={item.id}>
                    <Link className="underline" to={detailPath(type, item.id, search)}>
                      {item.title}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          )
        )
      })}
    </section>
  )
}
