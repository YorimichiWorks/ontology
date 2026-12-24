/** 静止画の上の点。左上が (0, 0)、右下が (1, 1)。 */
export interface Point {
  x: number
  y: number
}

/** 撮影する範囲(画素)。`source` は、範囲を指定したときの映像の大きさ。 */
export interface Region {
  x: number
  y: number
  width: number
  height: number
  sourceWidth: number
  sourceHeight: number
}

/** 範囲の一辺の最小値。小さすぎると、わずかな変化を別の画面とみなすため。 */
export const MIN_REGION_PIXELS = 32

/** 映像の大きさが範囲を指定したときと違い、同じ場所を切り抜けない。 */
export class FrameSizeChangedError extends Error {}

/** ドラッグした2点を範囲にする。小さすぎる場合は `null`。 */
export function toRegion(
  a: Point,
  b: Point,
  sourceWidth: number,
  sourceHeight: number,
): Region | null {
  const pixel = (ratio: number, size: number) => Math.round(Math.min(1, Math.max(0, ratio)) * size)
  const x = pixel(Math.min(a.x, b.x), sourceWidth)
  const y = pixel(Math.min(a.y, b.y), sourceHeight)
  const width = pixel(Math.max(a.x, b.x), sourceWidth) - x
  const height = pixel(Math.max(a.y, b.y), sourceHeight) - y
  if (width < MIN_REGION_PIXELS || height < MIN_REGION_PIXELS) return null
  return { x, y, width, height, sourceWidth, sourceHeight }
}
