import type { Thumbnail } from './types'

/** 明るさの差がこれを超えた画素を「変わった」とみなす。映像の圧縮によるノイズを無視するため。 */
export const PIXEL_THRESHOLD = 24

/** 変わった画素の割合がこれを超えたら、別の画面とみなす。マウスカーソルの移動を無視するため。 */
export const CHANGED_RATIO_THRESHOLD = 0.002

interface Rgba {
  width: number
  height: number
  data: Uint8ClampedArray
}

/** RGBA の画素を、明るさだけの白黒の画像にする。 */
export function toGrayscale({ width, height, data }: Rgba): Thumbnail {
  const gray = new Uint8Array(width * height)
  for (let i = 0; i < gray.length; i++) {
    const offset = i * 4
    gray[i] = Math.round(
      0.299 * data[offset]! + 0.587 * data[offset + 1]! + 0.114 * data[offset + 2]!,
    )
  }
  return { width, height, data: gray }
}

/** 変わった画素の割合(0〜1)。大きさが違う画像は、すべて変わったとみなす。 */
export function changedRatio(a: Thumbnail, b: Thumbnail): number {
  if (a.width !== b.width || a.height !== b.height) return 1
  if (a.data.length === 0) return 0
  let changed = 0
  for (let i = 0; i < a.data.length; i++) {
    if (Math.abs(a.data[i]! - b.data[i]!) > PIXEL_THRESHOLD) changed++
  }
  return changed / a.data.length
}

export function isSameFrame(a: Thumbnail, b: Thumbnail): boolean {
  return changedRatio(a, b) <= CHANGED_RATIO_THRESHOLD
}
