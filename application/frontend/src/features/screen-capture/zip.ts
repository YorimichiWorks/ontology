import { zip } from 'fflate'

/** 撮影順の番号を付けたファイル名。`index` は 0 始まり。 */
export function slideFileName(index: number): string {
  return `slide-${String(index + 1).padStart(3, '0')}.png`
}

/** 撮影した順に `slide-001.png`, `slide-002.png` … と名前を付けて ZIP にする。 */
export async function createZip(images: Blob[]): Promise<Blob> {
  const entries: Record<string, Uint8Array> = {}
  await Promise.all(
    images.map(async (image, index) => {
      entries[slideFileName(index)] = new Uint8Array(await image.arrayBuffer())
    }),
  )
  // PNG は圧縮済みのため、ZIP では圧縮しない(level 0)。時間だけがかかり、ほぼ小さくならない。
  const data = await new Promise<Uint8Array>((resolve, reject) =>
    zip(entries, { level: 0 }, (error, result) => (error ? reject(error) : resolve(result))),
  )
  return new Blob([data as Uint8Array<ArrayBuffer>], { type: 'application/zip' })
}

/** `capture-20261211-143015` の形の名前。時刻は利用者の地域の時刻。 */
export function captureName(date: Date): string {
  const pad = (value: number) => String(value).padStart(2, '0')
  const day = `${date.getFullYear()}${pad(date.getMonth() + 1)}${pad(date.getDate())}`
  const time = `${pad(date.getHours())}${pad(date.getMinutes())}${pad(date.getSeconds())}`
  return `capture-${day}-${time}`
}

export function zipFileName(date: Date): string {
  return `${captureName(date)}.zip`
}
