import { ArrowLeft, FileUp, Plus } from 'lucide-react'
import { Link, Navigate, useLocation, useParams, useSearchParams } from 'react-router-dom'
import { PageHeader } from '@/shared/ui'
import { Button } from '@/shared/ui/button'
import { cn } from '@/shared/lib/utils'
import { CreatePane } from '../components/CreatePane'
import { EntryList } from '../components/EntryList'
import { ImportPane } from '../components/ImportPane'
import { KnowledgeToolbar } from '../components/KnowledgeToolbar'
import { NotePane } from '../components/NotePane'
import { SourcePane } from '../components/SourcePane'
import { TagPane } from '../components/TagPane'
import { useEntries } from '../hooks/use-entries'
import { createPath, importPath, isKnowledgeType, listPath } from '../lib/paths'
import type { KnowledgeType } from '../types'

export function KnowledgePage({
  creating = false,
  importing = false,
}: {
  creating?: boolean
  importing?: boolean
}) {
  const { type, id } = useParams()
  // タグは単独では作らない(ノートの編集で付ける)。
  if (!isKnowledgeType(type) || ((creating || importing) && type === 'tags')) {
    return <Navigate to="/knowledge/notes" replace />
  }
  return <KnowledgeView type={type} id={id} creating={creating} importing={importing} />
}

/** 一覧と詳細の 2 ペイン。狭い画面では、詳細を開いている間は詳細だけを出す。 */
function KnowledgeView({
  type,
  id,
  creating,
  importing,
}: {
  type: KnowledgeType
  id: string | undefined
  creating: boolean
  importing: boolean
}) {
  const [params] = useSearchParams()
  const { search } = useLocation()
  const list = useEntries({
    type,
    q: params.get('q') ?? '',
    tag: params.get('tag') ?? '',
    kind: params.get('kind') ?? '',
  })
  const selected = creating || importing || id !== undefined

  return (
    <div className="space-y-6">
      <PageHeader
        title="ナレッジ"
        description="ノート、資料、タグを検索して、内容を確認・作成・更新・削除します。"
      />
      <div className="grid gap-6 lg:grid-cols-[minmax(0,22rem)_minmax(0,1fr)]">
        <section aria-label="検索と一覧" className={cn('space-y-4', selected && 'hidden lg:block')}>
          <KnowledgeToolbar key={search} type={type} />
          {type !== 'tags' && (
            <div className="space-y-2">
              <Button asChild variant="outline" className="w-full">
                <Link to={createPath(type, search)}>
                  <Plus />
                  新規作成
                </Link>
              </Button>
              <Button asChild variant="outline" className="w-full">
                <Link to={importPath(type, search)}>
                  <FileUp />
                  JSON から一括作成
                </Link>
              </Button>
            </div>
          )}
          <EntryList
            entries={list.entries}
            selectedId={id}
            loading={list.loading}
            errorMessage={list.errorMessage}
            truncated={list.truncated}
            hasMore={list.hasMore}
            loadingMore={list.loadingMore}
            onLoadMore={list.loadMore}
          />
        </section>

        <section aria-label="詳細" className={cn(!selected && 'hidden lg:block')}>
          {selected && (
            <Link
              to={listPath(type, search)}
              className="mb-4 inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground lg:hidden"
            >
              <ArrowLeft className="size-4" />
              一覧に戻る
            </Link>
          )}
          {importing && type !== 'tags' ? (
            <ImportPane key={type} type={type} />
          ) : creating && type !== 'tags' ? (
            <CreatePane key={type} type={type} />
          ) : id === undefined ? (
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
