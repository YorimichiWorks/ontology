export type Point = { x: number; y: number }
export function region(a: Point, b: Point) {
  return {
    left: Math.min(a.x, b.x),
    top: Math.min(a.y, b.y),
    right: Math.max(a.x, b.x),
    bottom: Math.max(a.y, b.y),
  }
}
export function crop(video: HTMLVideoElement, box: ReturnType<typeof region>) {
  const { videoWidth: w, videoHeight: h } = video
  const x = Math.round(box.left * w),
    y = Math.round(box.top * h)
  const width = Math.round(box.right * w) - x,
    height = Math.round(box.bottom * h) - y
  if (width < 1 || height < 1 || video.readyState < 2) throw new Error('Invalid frame')
  const canvas = new OffscreenCanvas(width, height)
  const ctx = canvas.getContext('2d')
  if (!ctx) throw new Error('Canvas unavailable')
  ctx.drawImage(video, x, y, width, height, 0, 0, width, height)
  return canvas.convertToBlob({ type: 'image/png' })
}
