import { toGrayscale } from './frame-diff'
import type { CaptureFrame, CaptureSession, Thumbnail } from './types'

/** 差分の比較に使う縮小画像の幅。 */
const THUMBNAIL_WIDTH = 160

// Chrome 系だけが持つ API で、TypeScript の DOM の型にない。
declare class ImageCapture {
  constructor(track: MediaStreamTrack)
  grabFrame(): Promise<ImageBitmap>
}

/**
 * 画面共有と、映像トラックからのフレームの取り出しが使えるか。
 * `<video>` の描画に頼らず `ImageCapture` で取り出すのは、タブが背後に回っても撮れるようにするため。
 */
export function isScreenCaptureSupported(): boolean {
  return (
    typeof navigator.mediaDevices?.getDisplayMedia === 'function' &&
    'ImageCapture' in globalThis &&
    'OffscreenCanvas' in globalThis
  )
}

/** 共有する画面を利用者に選んでもらい、共有を始める。拒否されると `NotAllowedError` になる。 */
export async function startDisplayCapture(): Promise<CaptureSession> {
  const stream = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: false })
  const [track] = stream.getVideoTracks()
  if (track === undefined) {
    stream.getTracks().forEach((t) => t.stop())
    throw new Error('映像のない共有は扱えない')
  }
  const imageCapture = new ImageCapture(track)

  return {
    stream,
    async grab() {
      return toFrame(await imageCapture.grabFrame())
    },
    stop() {
      stream.getTracks().forEach((t) => t.stop())
    },
    onEnded(listener) {
      track.addEventListener('ended', listener)
    },
  }
}

function toFrame(bitmap: ImageBitmap): CaptureFrame {
  return {
    thumbnail: toThumbnail(bitmap),
    toPng: () => toPng(bitmap),
    close: () => bitmap.close(),
  }
}

function toThumbnail(bitmap: ImageBitmap): Thumbnail {
  const width = Math.min(THUMBNAIL_WIDTH, bitmap.width)
  const height = Math.max(1, Math.round((bitmap.height * width) / bitmap.width))
  const canvas = new OffscreenCanvas(width, height)
  const context = canvas.getContext('2d', { willReadFrequently: true })
  if (context === null) throw new Error('canvas を使えない')
  // 縮小時に細い文字が消えないよう、画素を間引かずに平均させる。
  context.imageSmoothingQuality = 'high'
  context.drawImage(bitmap, 0, 0, width, height)
  return toGrayscale(context.getImageData(0, 0, width, height))
}

function toPng(bitmap: ImageBitmap): Promise<Blob> {
  const canvas = new OffscreenCanvas(bitmap.width, bitmap.height)
  const context = canvas.getContext('2d')
  if (context === null) throw new Error('canvas を使えない')
  context.drawImage(bitmap, 0, 0)
  return canvas.convertToBlob({ type: 'image/png' })
}
