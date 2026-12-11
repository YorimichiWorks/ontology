import { X } from 'lucide-react'
import type { CapturedImage } from '../types'

/** 撮影した画像の一覧。番号は ZIP の中のファイル名の連番と一致する。 */
export function CapturedImageList({
  images,
  onRemove,
}: {
  images: CapturedImage[]
  onRemove: (id: number) => void
}) {
  if (images.length === 0) {
    return (
      <p className="rounded-lg border border-dashed p-8 text-center text-sm text-muted-foreground">
        撮影した画像はまだありません。
      </p>
    )
  }

  return (
    <ol className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {images.map((image, index) => {
        const label = `${index + 1}枚目`
        return (
          <li key={image.id} className="group relative overflow-hidden rounded-lg border bg-card">
            <img src={image.url} alt={label} className="aspect-video w-full object-contain" />
            <div className="flex items-center justify-between border-t px-3 py-1.5 text-sm">
              <span className="text-muted-foreground">{label}</span>
              <button
                type="button"
                aria-label={`${label}を削除`}
                onClick={() => onRemove(image.id)}
                className="rounded-md p-1 text-muted-foreground transition-colors outline-none hover:bg-accent hover:text-foreground focus-visible:ring-[3px] focus-visible:ring-ring/50"
              >
                <X className="size-4" />
              </button>
            </div>
          </li>
        )
      })}
    </ol>
  )
}
