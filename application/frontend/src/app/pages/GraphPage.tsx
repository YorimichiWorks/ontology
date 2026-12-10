import { Waypoints } from 'lucide-react'
import { ComingSoon, PageHeader } from '@/shared/ui'

export function GraphPage() {
  return (
    <div className="space-y-8">
      <PageHeader title="グラフ" description="ノードと関係のつながりを可視化します。" />
      <ComingSoon icon={Waypoints} message="グラフの表示はこれから追加します。" />
    </div>
  )
}
