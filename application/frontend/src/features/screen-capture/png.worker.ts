// 受け取った画像を PNG に変換して返す。
// メインスレッドの `convertToBlob` は、背面のタブでは1秒ほど待たされることがあるため、Worker で行う。
import type { PngRequest, PngResponse } from './png-encoder'

self.onmessage = async (event: MessageEvent<PngRequest>) => {
  const { id, bitmap } = event.data
  let response: PngResponse
  try {
    const canvas = new OffscreenCanvas(bitmap.width, bitmap.height)
    const context = canvas.getContext('2d')
    if (context === null) throw new Error('canvas を使えない')
    context.drawImage(bitmap, 0, 0)
    response = { id, blob: await canvas.convertToBlob({ type: 'image/png' }) }
  } catch (error) {
    response = { id, error: String(error) }
  } finally {
    bitmap.close()
  }
  self.postMessage(response)
}
