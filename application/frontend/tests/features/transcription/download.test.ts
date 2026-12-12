import { downloadText, transcriptFileName } from '@/features/transcription/lib/download'

describe('transcriptFileName', () => {
  it('ローカルの日付から、ゼロ埋めした名前を作る', () => {
    expect(transcriptFileName('text', new Date(2026, 0, 5, 23, 59))).toBe(
      'transcript-2026-01-05.txt',
    )
    expect(transcriptFileName('text', new Date(2026, 11, 12))).toBe('transcript-2026-12-12.txt')
  })

  it('Markdown は拡張子を .md にする', () => {
    expect(transcriptFileName('markdown', new Date(2026, 11, 12))).toBe('transcript-2026-12-12.md')
  })
})

describe('downloadText', () => {
  it('.md は Markdown の Blob にする', () => {
    let blob: Blob | undefined
    URL.createObjectURL = vi.fn((value: Blob) => {
      blob = value
      return 'blob:x'
    })
    URL.revokeObjectURL = vi.fn()
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})

    downloadText('## 見出し', 'a.md')

    expect(blob?.type).toBe('text/markdown;charset=utf-8')
    click.mockRestore()
  })

  it('UTF-8 の Blob を、指定した名前で保存させ、URL を解放する', async () => {
    let blob: Blob | undefined
    URL.createObjectURL = vi.fn((value: Blob) => {
      blob = value
      return 'blob:x'
    })
    URL.revokeObjectURL = vi.fn()
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})

    downloadText('こんにちは', 'a.txt')

    const clicked = click.mock.contexts[0] as HTMLAnchorElement
    expect(clicked.download).toBe('a.txt')
    expect(clicked.href).toBe('blob:x')
    expect(blob?.type).toBe('text/plain;charset=utf-8')
    expect(await blob?.text()).toBe('こんにちは')
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:x')
    expect(document.querySelector('a[download]')).toBeNull()
    click.mockRestore()
  })
})
