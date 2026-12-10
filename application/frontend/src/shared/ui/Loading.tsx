export function Loading({ label = '読み込み中…' }: { label?: string }) {
  return (
    <p role="status" className="text-sm text-muted-foreground">
      {label}
    </p>
  )
}
