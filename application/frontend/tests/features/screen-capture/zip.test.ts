import { strFromU8, unzipSync } from 'fflate'
import { createZip, zipFileName } from '@/features/screen-capture/zip'

describe('createZip', () => {
  it('撮影した順に連番のファイル名で ZIP にまとめる', async () => {
    const images = [new Blob(['first']), new Blob(['second'])]

    const zip = await createZip(images)

    expect(zip.type).toBe('application/zip')
    const files = unzipSync(new Uint8Array(await zip.arrayBuffer()))
    expect(Object.keys(files).sort()).toEqual(['slide-001.png', 'slide-002.png'])
    expect(strFromU8(files['slide-001.png']!)).toBe('first')
    expect(strFromU8(files['slide-002.png']!)).toBe('second')
  })
})

describe('zipFileName', () => {
  it('日時を含むファイル名にする', () => {
    expect(zipFileName(new Date(2026, 11, 1, 9, 5, 3))).toBe('capture-20261201-090503.zip')
  })
})
