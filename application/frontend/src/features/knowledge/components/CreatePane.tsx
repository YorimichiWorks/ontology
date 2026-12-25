import { useLocation, useNavigate } from 'react-router-dom'
import { detailPath, listPath } from '../lib/paths'
import { NoteForm } from './NoteForm'
import { SourceForm } from './SourceForm'

/** 新規作成のフォーム。保存後は作成した項目の詳細へ、キャンセルは一覧へ移る。 */
export function CreatePane({ type }: { type: 'notes' | 'sources' }) {
  const { search } = useLocation()
  const navigate = useNavigate()
  const cancel = () => navigate(listPath(type, search))

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold">{type === 'notes' ? 'ノート' : '資料'}の新規作成</h2>
      {type === 'notes' ? (
        <NoteForm onSaved={(id) => navigate(detailPath('note', id, search))} onCancel={cancel} />
      ) : (
        <SourceForm
          onSaved={(id) => navigate(detailPath('source', id, search))}
          onCancel={cancel}
        />
      )}
    </div>
  )
}
