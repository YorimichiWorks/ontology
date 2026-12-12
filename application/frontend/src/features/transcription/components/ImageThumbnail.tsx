import { useEffect, useRef } from 'react'

/** 表示している間だけ Object URL を持ち、表示しなくなったら解放する。 */
export function ImageThumbnail({ file }: { file: File }) {
  const imageRef = useRef<HTMLImageElement>(null)

  useEffect(() => {
    const image = imageRef.current
    if (image === null || typeof URL.createObjectURL !== 'function') {
      return
    }
    const url = URL.createObjectURL(file)
    image.src = url
    return () => {
      image.removeAttribute('src')
      URL.revokeObjectURL(url)
    }
  }, [file])

  return (
    <div className="size-12 shrink-0 overflow-hidden rounded-md border bg-muted">
      <img ref={imageRef} alt="" decoding="async" className="size-full object-cover" />
    </div>
  )
}
