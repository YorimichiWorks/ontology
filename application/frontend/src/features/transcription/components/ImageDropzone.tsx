import { Upload } from 'lucide-react'
import { useRef, useState } from 'react'
import type { DragEvent } from 'react'
import { cn } from '@/shared/lib/utils'
import { ACCEPTED_TYPES, MAX_IMAGE_BYTES, MAX_IMAGES, MAX_PDF_BYTES, PDF_TYPE } from '../lib/limits'

/** 画像と PDF の選択とドラッグ&ドロップ。 */
export function ImageDropzone({
  onFiles,
  disabled = false,
}: {
  onFiles: (files: File[]) => void
  disabled?: boolean
}) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)

  const onDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault()
    setDragging(false)
    if (!disabled) {
      onFiles([...event.dataTransfer.files])
    }
  }

  return (
    <div
      onDragOver={(event) => {
        event.preventDefault()
        setDragging(true)
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={onDrop}
      className={cn(
        'flex flex-col items-center gap-3 rounded-xl border border-dashed bg-card/50 p-8 text-center transition-colors',
        dragging && 'border-primary bg-primary/5',
      )}
    >
      <Upload className="size-6 text-primary" aria-hidden />
      <p className="text-sm">
        画像または PDF をここにドロップするか、
        <button
          type="button"
          disabled={disabled}
          className="font-medium text-primary underline-offset-4 hover:underline disabled:opacity-50"
          onClick={() => inputRef.current?.click()}
        >
          ファイルを選択
        </button>
        してください。
      </p>
      <p className="text-xs text-muted-foreground">
        PNG、JPEG、WebP は 1 枚 {MAX_IMAGE_BYTES / 1024 / 1024} MiB まで。PDF は 1 件{' '}
        {MAX_PDF_BYTES / 1024 / 1024} MiB までで、1 ページを 1 枚と数えます。合わせて最大{' '}
        {MAX_IMAGES} 枚。
      </p>
      <input
        ref={inputRef}
        type="file"
        multiple
        hidden
        data-testid="image-input"
        disabled={disabled}
        accept={[...ACCEPTED_TYPES, PDF_TYPE].join(',')}
        onChange={(event) => {
          onFiles([...(event.target.files ?? [])])
          // 同じファイルを選び直しても change が発火するようにする。
          event.target.value = ''
        }}
      />
    </div>
  )
}
