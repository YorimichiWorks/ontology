import { expandFiles } from '@/features/transcription/lib/expand-files'
import { PdfOpenError } from '@/features/transcription/lib/open-pdf'
import type { OpenPdf } from '@/features/transcription/lib/open-pdf'
import { fakeOpenPdf, imageFile, pdfFile } from './helpers'

function expand(files: File[], openPdf: OpenPdf, existingCount = 0) {
  return expandFiles(files, existingCount, {
    openPdf,
    signal: new AbortController().signal,
    onProgress: () => {},
  })
}

describe('expandFiles', () => {
  it('PDF を 1 ページ 1 枚の JPEG にし、前後の画像との順序を保つ', async () => {
    const { openPdf, close } = fakeOpenPdf(2)

    const { items, rejected } = await expand(
      [imageFile('a.png'), pdfFile('b.pdf'), imageFile('c.png')],
      openPdf,
    )

    expect(items.map((i) => i.file.name)).toEqual(['a.png', 'b.pdf p.001', 'b.pdf p.002', 'c.png'])
    expect(items[1]!.file.type).toBe('image/jpeg')
    expect(new Set(items.map((i) => i.id)).size).toBe(4)
    expect(rejected).toEqual([])
    expect(close).toHaveBeenCalledOnce()
  })

  it('合計がちょうど 1000 枚なら受け付け、超える PDF は 1 ページも変換せず除外する', async () => {
    const fits = await expand([pdfFile('a.pdf')], fakeOpenPdf(3).openPdf, 997)
    expect(fits.items).toHaveLength(3)

    const over = fakeOpenPdf(3)
    const { items, rejected } = await expand([pdfFile('a.pdf')], over.openPdf, 998)
    expect(items).toEqual([])
    expect(rejected[0]!.reason).toContain('3 ページ')
    expect(over.renderPage).not.toHaveBeenCalled()
    expect(over.close).toHaveBeenCalledOnce()
  })

  it('PDF のページで 1000 枚に達したら、後ろの画像を除外する', async () => {
    const { items, rejected } = await expand(
      [pdfFile('a.pdf'), imageFile('b.png')],
      fakeOpenPdf(3).openPdf,
      997,
    )

    expect(items).toHaveLength(3)
    expect(rejected.map((r) => r.name)).toEqual(['b.png'])
  })

  it('一覧が 1000 枚を超える分の画像を除外する', async () => {
    const files = Array.from({ length: 5 }, (_, i) => imageFile(`p${i}.png`))

    const { items, rejected } = await expand(files, fakeOpenPdf(1).openPdf, 997)

    expect(items.map((i) => i.file.name)).toEqual(['p0.png', 'p1.png', 'p2.png'])
    expect(rejected.map((r) => r.name)).toEqual(['p3.png', 'p4.png'])
    expect(rejected[0]!.reason).toContain('1000')
  })

  it('空きがなければ、PDF を開かずに除外する', async () => {
    const { openPdf } = fakeOpenPdf(1)

    const { items, rejected } = await expand([pdfFile('a.pdf')], openPdf, 1000)

    expect(items).toEqual([])
    expect(rejected).toEqual([{ name: 'a.pdf', reason: '1000 枚を超えるため追加できません' }])
    expect(openPdf).not.toHaveBeenCalled()
  })

  it('開けない PDF は理由つきで除外し、ほかのファイルは続ける', async () => {
    const openPdf = vi
      .fn<OpenPdf>()
      .mockRejectedValueOnce(new PdfOpenError('パスワード付きの PDF は処理できません'))
      .mockRejectedValueOnce(new Error('internal'))

    const { items, rejected } = await expand(
      [pdfFile('a.pdf'), pdfFile('b.pdf'), imageFile('c.png')],
      openPdf,
    )

    expect(items.map((i) => i.file.name)).toEqual(['c.png'])
    expect(rejected).toEqual([
      { name: 'a.pdf', reason: 'パスワード付きの PDF は処理できません' },
      { name: 'b.pdf', reason: 'PDF を開けませんでした' },
    ])
  })

  it('変換できないページと大きすぎるページは、ページ番号つきで除外する', async () => {
    const { openPdf, renderPage } = fakeOpenPdf(3)
    renderPage.mockRejectedValueOnce(new Error('broken'))
    renderPage.mockResolvedValueOnce(new Blob([new Uint8Array(5 * 1024 * 1024 + 1)]))

    const { items, rejected } = await expand([pdfFile('a.pdf')], openPdf)

    expect(items.map((i) => i.file.name)).toEqual(['a.pdf p.003'])
    expect(rejected.map((r) => r.name)).toEqual(['a.pdf p.001', 'a.pdf p.002'])
  })
})
