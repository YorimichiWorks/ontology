import { Search } from 'lucide-react'
import { ComingSoon, PageHeader } from '@/shared/ui'

export function SearchPage() {
  return (
    <div className="space-y-8">
      <PageHeader title="検索" description="キーワードでノードや関係を探します。" />
      <ComingSoon icon={Search} message="検索機能はこれから追加します。" />
    </div>
  )
}
