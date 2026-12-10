import { Link } from 'react-router-dom'
import { Button } from '@/shared/ui/button'

export function NotFoundPage() {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center gap-4 text-center">
      <p className="bg-gradient-to-br from-brand-from to-brand-to bg-clip-text text-6xl font-bold text-transparent">
        404
      </p>
      <h1 className="text-xl font-semibold">ページが見つかりません</h1>
      <Button asChild variant="outline">
        <Link to="/">ホームへ戻る</Link>
      </Button>
    </div>
  )
}
