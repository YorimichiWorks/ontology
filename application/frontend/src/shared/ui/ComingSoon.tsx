import type { LucideIcon } from 'lucide-react'

/** 中身がまだない画面に置く表示。 */
export function ComingSoon({ icon: Icon, message }: { icon: LucideIcon; message: string }) {
  return (
    <div className="flex min-h-80 flex-col items-center justify-center gap-4 rounded-xl border border-dashed bg-card/50 p-10 text-center">
      <div className="flex size-14 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-from/15 to-brand-to/15 text-primary ring-1 ring-primary/15">
        <Icon className="size-6" />
      </div>
      <div className="space-y-1">
        <p className="font-medium">準備中です</p>
        <p className="max-w-sm text-sm text-muted-foreground">{message}</p>
      </div>
    </div>
  )
}
