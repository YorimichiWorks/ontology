import { ArrowLeft } from 'lucide-react'
import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import {
  Link,
  Navigate,
  useLocation,
  useNavigate,
  useParams,
  useSearchParams,
} from 'react-router-dom'
import { PageHeader } from '@/shared/ui'
import { cn } from '@/shared/lib/utils'
import { BulkDeleteBar, useBulkDeleteFlow } from '../components/BulkDeleteBar'
import { EntryList } from '../components/EntryList'
import { KnowledgeToolbar } from '../components/KnowledgeToolbar'
import { NotePane } from '../components/NotePane'
import { SourcePane } from '../components/SourcePane'
import { TagPane } from '../components/TagPane'
import { useEntries } from '../hooks/use-entries'
import { isKnowledgeType, listPath } from '../lib/paths'
import type { Entry, KnowledgeType } from '../types'

export function KnowledgePage() {
  const { type, id } = useParams()
  if (!isKnowledgeType(type)) {
    return <Navigate to="/knowledge/notes" replace />
  }
  return <KnowledgeView type={type} id={id} />
}

/**
 * 一覧と詳細の 2 ペイン。広い画面では画面の高さに収め、一覧と詳細を別々にスクロールする。
 * 狭い画面では、詳細を開いている間は詳細だけを出し、ページ全体をスクロールする。
 */
function KnowledgeView({ type, id }: { type: KnowledgeType; id: string | undefined }) {
  const { search } = useLocation()
  const selected = id !== undefined

  // 項目を切り替えてもページは作り直さないため、狭い画面で下の方から選んでも先頭を出す。
  useLayoutEffect(() => {
    document.documentElement.scrollTop = 0
  }, [id])

  // 8rem は、上部バー(4rem)と本体の上下の余白(4rem)。低い画面では 32rem を下回らない。
  return (
    <div className="space-y-6 lg:flex lg:h-[calc(100svh-8rem)] lg:min-h-[32rem] lg:flex-col">
      <PageHeader
        title="ナレッジ"
        description="ノート、資料、タグを検索して、内容を確認・更新・削除します。"
      />
      <div className="grid gap-6 lg:min-h-0 lg:flex-1 lg:grid-cols-[minmax(0,22rem)_minmax(0,1fr)] lg:grid-rows-[minmax(0,1fr)]">
        <section
          aria-label="検索と一覧"
          className={cn('space-y-4 lg:flex lg:min-h-0 lg:flex-col', selected && 'hidden')}
        >
          <KnowledgeToolbar key={search} type={type} />
          {/* 種別や検索条件が変わったら、選択を解除する。 */}
          <SelectableEntries key={`${type}${search}`} type={type} selectedId={id} />
        </section>

        {/* 項目ごとに作り直して、前の項目のスクロール位置を残さない。 */}
        <section
          key={id ?? ''}
          aria-label="詳細"
          className={cn(
            'lg:-m-1 lg:min-h-0 lg:overflow-y-auto lg:p-1',
            !selected && 'hidden lg:block',
          )}
        >
          {selected && (
            <Link
              to={listPath(type, search)}
              className="mb-4 inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground lg:hidden"
            >
              <ArrowLeft className="size-4" />
              一覧に戻る
            </Link>
          )}
          {id === undefined ? (
            <p className="rounded-xl border border-dashed p-8 text-center text-sm text-muted-foreground">
              一覧から選ぶと、内容を表示します。
            </p>
          ) : type === 'notes' ? (
            <NotePane id={id} />
          ) : type === 'sources' ? (
            <SourcePane id={id} />
          ) : (
            <TagPane key={id} name={id} />
          )}
        </section>
      </div>
    </div>
  )
}

/** 一覧と、まとめて削除する項目の選択。 */
function SelectableEntries({
  type,
  selectedId,
}: {
  type: KnowledgeType
  selectedId: string | undefined
}) {
  const [params] = useSearchParams()
  const { search } = useLocation()
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const list = useEntries({
    type,
    q: params.get('q') ?? '',
    tag: params.get('tag') ?? '',
    kind: params.get('kind') ?? '',
  })
  const [checked, setChecked] = useState<ReadonlySet<string>>(new Set())
  const selected = list.entries.filter((entry) => checked.has(entry.id))

  // 削除の実行中に別の項目を開くことがあるため、終了時点で開いている項目を参照する。
  const openId = useRef(selectedId)
  useEffect(() => {
    openId.current = selectedId
  }, [selectedId])

  async function onDeleted(deleted: Entry[]) {
    const ids = new Set(deleted.map((entry) => entry.id))
    setChecked((current) => new Set([...current].filter((id) => !ids.has(id))))
    if (openId.current !== undefined && ids.has(openId.current)) {
      await navigate(listPath(type, search), { flushSync: true })
    }
    for (const entry of deleted) {
      if (entry.type !== 'tag') {
        queryClient.removeQueries({ queryKey: ['knowledge', entry.type, entry.id] })
      }
    }
  }

  const flow = useBulkDeleteFlow((deleted) => void onDeleted(deleted))

  function toggle(id: string) {
    setChecked((current) => {
      const next = new Set(current)
      if (!next.delete(id)) {
        next.add(id)
      }
      return next
    })
  }

  return (
    <>
      <BulkDeleteBar
        entries={list.entries}
        selected={selected}
        onSelectAll={(all) => setChecked(new Set(all ? list.entries.map((entry) => entry.id) : []))}
        flow={flow}
      />
      {/* 負の余白と内側の余白で、フォーカスの枠が切れないようにする。 */}
      <div className="lg:-m-1 lg:min-h-0 lg:flex-1 lg:overflow-y-auto lg:p-1">
        <EntryList
          entries={list.entries}
          selectedId={selectedId}
          loading={list.loading}
          errorMessage={list.errorMessage}
          truncated={list.truncated}
          hasMore={list.hasMore}
          loadingMore={list.loadingMore}
          onLoadMore={list.loadMore}
          checkedIds={checked}
          onToggle={toggle}
          locked={flow.locked}
        />
      </div>
    </>
  )
}
