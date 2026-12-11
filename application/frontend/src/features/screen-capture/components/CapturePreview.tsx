import { useEffect, useRef } from 'react'

/** 共有中の画面のプレビュー。 */
export function CapturePreview({ stream }: { stream: MediaStream }) {
  const videoRef = useRef<HTMLVideoElement>(null)

  useEffect(() => {
    const video = videoRef.current
    if (video === null) return
    video.srcObject = stream
    return () => {
      video.srcObject = null
    }
  }, [stream])

  return (
    <video
      ref={videoRef}
      autoPlay
      muted
      playsInline
      aria-label="共有中の画面のプレビュー"
      className="aspect-video w-full rounded-lg border bg-black object-contain"
    />
  )
}
