import { toGrayscale } from './frame-diff'
import { encodePng } from './png-encoder'
import { FrameSizeChangedError, type Region } from './region'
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
  return createCaptureSession(stream)
}

export function createCaptureSession(stream: MediaStream): CaptureSession {
  const [track] = stream.getVideoTracks()
  if (track === undefined) {
    stream.getTracks().forEach((t) => t.stop())
    throw new Error('映像のない共有は扱えない')
  }
  const imageCapture = new ImageCapture(track)

  return {
    stream,
    async grab(region) {
      const bitmap = await imageCapture.grabFrame()
      return toFrame(region ? await crop(bitmap, region) : bitmap)
    },
    stop() {
      stream.getTracks().forEach((t) => t.stop())
    },
    onEnded(listener) {
      track.addEventListener('ended', listener)
    },
  }
}

/** 範囲を切り抜く。元の画像は解放する。 */
async function crop(bitmap: ImageBitmap, region: Region): Promise<ImageBitmap> {
  try {
    if (bitmap.width !== region.sourceWidth || bitmap.height !== region.sourceHeight) {
      throw new FrameSizeChangedError()
    }
    return await createImageBitmap(bitmap, region.x, region.y, region.width, region.height)
  } finally {
    bitmap.close()
  }
}

function toFrame(bitmap: ImageBitmap): CaptureFrame {
  return {
    // PNG への変換で Worker に移すと 0 になるため、先に控える。
    width: bitmap.width,
    height: bitmap.height,
    thumbnail: toThumbnail(bitmap),
    toPng: () => encodePng(bitmap),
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
