import { acceptFiles, compareNames, fileId } from '@/features/transcription/lib/accept-files'
import { imageFile } from './helpers'

describe('acceptFiles', () => {
  it('PNG、JPEG、WebP を受け付け、ファイル名の自然順に並べる', () => {
    const files = [
      imageFile('page10.png'),
      imageFile('page2.jpg', { type: 'image/jpeg' }),
      imageFile('page1.webp', { type: 'image/webp' }),
    ]

    const { accepted, rejected } = acceptFiles(files, new Set(), 0)

    expect(accepted.map((f) => f.name)).toEqual(['page1.webp', 'page2.jpg', 'page10.png'])
    expect(rejected).toEqual([])
  })

  it('PDF は画像と別の上限で受け付ける', () => {
    const pdf = imageFile('b.pdf', { type: 'application/pdf', size: 5 * 1024 * 1024 + 1 })
    const huge = imageFile('huge.pdf', { type: 'application/pdf' })
    Object.defineProperty(huge, 'size', { value: 500 * 1024 * 1024 + 1 })

    const { accepted, rejected } = acceptFiles([pdf, huge], new Set(), 0)

    expect(accepted).toEqual([pdf])
    expect(rejected).toEqual([{ name: 'huge.pdf', reason: '500 MiB を超えています' }])
  })

  it('HEIC、GIF、種類が不明なファイルは理由つきで除外する', () => {
    const files = [
      imageFile('a.heic', { type: 'image/heic' }),
      imageFile('b.gif', { type: 'image/gif' }),
      imageFile('c', { type: '' }),
      imageFile('ok.png'),
    ]

    const { accepted, rejected } = acceptFiles(files, new Set(), 0)

    expect(accepted.map((f) => f.name)).toEqual(['ok.png'])
    expect(rejected.map((r) => r.name)).toEqual(['a.heic', 'b.gif', 'c'])
    expect(rejected[0]!.reason).toContain('PNG、JPEG、WebP')
  })

  it('5 MiB ちょうどは受け付け、超えたら除外する。空のファイルも除外する', () => {
    const limit = 5 * 1024 * 1024
    const files = [
      imageFile('edge.png', { size: limit }),
      imageFile('big.png', { size: limit + 1 }),
      imageFile('empty.png', { size: 0 }),
    ]

    const { accepted, rejected } = acceptFiles(files, new Set(), 0)

    expect(accepted.map((f) => f.name)).toEqual(['edge.png'])
    expect(rejected.find((r) => r.name === 'big.png')!.reason).toContain('5 MiB')
    expect(rejected.find((r) => r.name === 'empty.png')!.reason).toContain('空')
  })

  it('一覧にある同じファイルと、同じ選択の中の重複を除外する', () => {
    const existing = imageFile('a.png')
    const files = [imageFile('a.png'), imageFile('b.png'), imageFile('b.png')]

    const { accepted, rejected } = acceptFiles(files, new Set([fileId(existing)]), 1)

    expect(accepted.map((f) => f.name)).toEqual(['b.png'])
    expect(rejected).toHaveLength(2)
  })

  it('更新日時が違えば、同じ名前でも別のファイルとして扱う', () => {
    const { accepted } = acceptFiles(
      [imageFile('a.png', { modified: 1 }), imageFile('a.png', { modified: 2 })],
      new Set(),
      0,
    )

    expect(accepted).toHaveLength(2)
  })

  it('一覧が 1000 枚を超える分を除外する', () => {
    const files = Array.from({ length: 5 }, (_, i) => imageFile(`p${i}.png`))

    const { accepted, rejected } = acceptFiles(files, new Set(), 997)

    expect(accepted).toHaveLength(3)
    expect(rejected).toHaveLength(2)
    expect(rejected[0]!.reason).toContain('1000')
  })

  it('自然順の比較は数字を数として扱う', () => {
    expect(compareNames(imageFile('2.png'), imageFile('10.png'))).toBeLessThan(0)
  })
})
