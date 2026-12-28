import { ArrowLeft } from 'lucide-react'
import { Link, Navigate, NavLink, useLocation, useParams } from 'react-router-dom'
import { PageHeader } from '@/shared/ui'
import { cn } from '@/shared/lib/utils'
import { CreatePane } from '../components/CreatePane'
import { ImportPane } from '../components/ImportPane'
import { createPath, listPath } from '../lib/paths'
import type { CreateType } from '../lib/paths'

const TABS: { type: CreateType; label: string }[] = [
  { type: 'notes', label: 'ノート' },
  { type: 'sources', label: '資料' },
  { type: 'json', label: 'JSON から一括作成' },
]

/** 新規作成と一括作成のページ。一覧は出さず、入力だけを表示する。 */
export function KnowledgeCreatePage() {
  const { type } = useParams()
  const { search } = useLocation()
  const tab = TABS.find((item) => item.type === type)
  // タグは単独では作らない(ノートの編集で付ける)。
  if (tab === undefined) {
    return <Navigate to="/knowledge/notes" replace />
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <Link
        to={listPath(tab.type === 'json' ? 'notes' : tab.type, search)}
        className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4" />
        一覧に戻る
      </Link>
      <PageHeader title="ナレッジの作成" description="ノートと資料を追加します。" />
      <nav aria-label="作成方法" className="flex gap-1 rounded-lg bg-muted p-1">
        {TABS.map((item) => (
          // タブの移動は履歴に積まず、ブラウザの「戻る」で一覧へ戻れるようにする。
          <NavLink
            key={item.type}
            to={createPath(item.type, search)}
            replace
            className={({ isActive }) =>
              cn(
                'flex-1 rounded-md px-3 py-1.5 text-center text-sm font-medium transition-colors',
                isActive
                  ? 'bg-background text-foreground shadow-xs'
                  : 'text-muted-foreground hover:text-foreground',
              )
            }
          >
            {item.label}
          </NavLink>
        ))}
      </nav>
      {tab.type === 'json' ? <ImportPane /> : <CreatePane key={tab.type} type={tab.type} />}
    </div>
  )
}
