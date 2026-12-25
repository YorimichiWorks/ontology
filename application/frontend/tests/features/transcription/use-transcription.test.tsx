import { act, renderHook, waitFor } from '@testing-library/react'
import { ApiError } from '@/api'
import { useTranscription } from '@/features/transcription/hooks/use-transcription'
import { contentKey } from '@/features/transcription/lib/accept-files'
import { deferred, fakeClient, fakeOpenPdf, imageFile, memoryStore, pdfFile } from './helpers'

const noWait = { sleep: async () => {} }

function setup(postForm = vi.fn(), store = memoryStore()) {
  const post = vi.fn()
  const save = vi.fn()
  const close = vi.fn()
  const picker = vi.fn().mockResolvedValue({
    createWritable: async () => ({ write: save, close }),
  })
  vi.stubGlobal('showSaveFilePicker', picker)
  const client = fakeClient({ postForm, post })
  const hook = renderHook(() => useTranscription({ client, store, retry: noWait }))
  return { ...hook, postForm, post, save, store, picker, close }
}

const textOf = (form: FormData) => `本文:${(form.get('image') as File).name}`
const echo = vi.fn(async (_path: string, form: FormData) => ({ text: textOf(form) }))

describe('useTranscription', () => {
  afterEach(() => vi.unstubAllGlobals())

  beforeEach(() => {
    echo.mockClear()
  })

  it('追加した画像を自然順に並べ、除外した画像の理由を持つ', async () => {
    const { result } = setup()

    await act(() =>
      result.current.addFiles([
        imageFile('p10.png'),
        imageFile('p2.png'),
        imageFile('x.heic', { type: 'image/heic' }),
      ]),
    )

    expect(result.current.items.map((i) => i.file.name)).toEqual(['p2.png', 'p10.png'])
    expect(result.current.items.every((i) => i.status === 'waiting')).toBe(true)
    expect(result.current.rejected.map((r) => r.name)).toEqual(['x.heic'])
  })

  it('同時に送るのは 3 枚までで、成功した 1 枚ごとに保存する', async () => {
    const gates = Array.from({ length: 5 }, () => deferred<{ text: string }>())
    let call = 0
    const postForm = vi.fn<(path: string, form: FormData) => Promise<{ text: string }>>(
      () => gates[call++]!.promise,
    )
    const { result, store } = setup(postForm)
    await act(() =>
      result.current.addFiles(Array.from({ length: 5 }, (_, i) => imageFile(`p${i}.png`))),
    )

    let run!: Promise<void>
    act(() => {
      run = result.current.start()
    })
    await waitFor(() => expect(postForm).toHaveBeenCalledTimes(3))
    expect(result.current.counts).toMatchObject({ processing: 3, waiting: 2 })
    expect(result.current.running).toBe(true)

    await act(async () => gates[0]!.resolve({ text: 'one' }))
    await waitFor(() => expect(postForm).toHaveBeenCalledTimes(4))
    expect(store.data.size).toBe(1)

    await act(async () => {
      gates.forEach((gate, i) => gate.resolve({ text: `t${i}` }))
      await run
    })
    expect(result.current.counts).toMatchObject({ done: 5, waiting: 0, processing: 0 })
    expect(result.current.running).toBe(false)
    expect(store.data.size).toBe(5)
    expect(postForm.mock.calls[0]![0]).toBe('/api/v1/transcriptions')
  })

  it('保存済みの画像は再利用し、未処理の画像だけを送る', async () => {
    const stored = imageFile('p1.png')
    const store = memoryStore({ [await contentKey(stored)]: '保存済みの本文' })
    const { result, postForm } = setup(echo, store)

    await act(() => result.current.addFiles([stored, imageFile('p2.png')]))
    await waitFor(() => expect(result.current.counts.done).toBe(1))
    await act(() => result.current.start())

    expect(postForm).toHaveBeenCalledOnce()
    expect(textOf(postForm.mock.calls[0]![1])).toBe('本文:p2.png')
    expect(result.current.items[0]).toMatchObject({ status: 'done', text: '保存済みの本文' })
  })

  it('429 は待って再試行し、成功すれば完了になる', async () => {
    const postForm = vi
      .fn()
      .mockRejectedValueOnce(new ApiError(429, '混み合っています', 1))
      .mockResolvedValue({ text: '本文' })
    const { result } = setup(postForm)
    await act(() => result.current.addFiles([imageFile('a.png')]))

    await act(() => result.current.start())

    expect(postForm).toHaveBeenCalledTimes(2)
    expect(result.current.items[0]).toMatchObject({ status: 'done', text: '本文' })
  })

  it('再試行できない失敗は 1 回で失敗にし、失敗した画像だけを再試行できる', async () => {
    const postForm = vi.fn(async (_path: string, form: FormData) => {
      if ((form.get('image') as File).name === 'bad.png') {
        throw new ApiError(415, 'PNG、JPEG、WebP の画像を指定してください。')
      }
      return { text: '本文' }
    })
    const { result } = setup(postForm)
    await act(() => result.current.addFiles([imageFile('bad.png'), imageFile('ok.png')]))

    await act(() => result.current.start())

    expect(postForm).toHaveBeenCalledTimes(2)
    expect(result.current.counts).toMatchObject({ done: 1, failed: 1 })
    expect(result.current.items.find((i) => i.status === 'failed')?.error).toContain('PNG')

    postForm.mockClear()
    postForm.mockResolvedValue({ text: '直った' })
    await act(() => result.current.retryFailed())

    expect(postForm).toHaveBeenCalledOnce()
    expect(result.current.counts).toMatchObject({ done: 2, failed: 0 })
  })

  it('通信の失敗は 3 回再試行したあとに失敗にする', async () => {
    const postForm = vi.fn().mockRejectedValue(new TypeError('Failed to fetch'))
    const { result } = setup(postForm)
    await act(() => result.current.addFiles([imageFile('a.png')]))

    await act(() => result.current.start())

    expect(postForm).toHaveBeenCalledTimes(4)
    expect(result.current.items[0]!.status).toBe('failed')
    expect(result.current.items[0]!.error).toContain('通信')
  })

  it('401 を受けたら残りを送らず、その画像は未処理に戻す', async () => {
    const postForm = vi
      .fn()
      .mockResolvedValueOnce({ text: '一枚目' })
      .mockRejectedValue(new ApiError(401, '認証に失敗しました。'))
    const { result } = setup(postForm)
    await act(() =>
      result.current.addFiles(Array.from({ length: 6 }, (_, i) => imageFile(`p${i}.png`))),
    )

    await act(() => result.current.start())

    expect(result.current.counts.failed).toBe(0)
    expect(result.current.counts.done).toBe(1)
    expect(postForm.mock.calls.length).toBeLessThan(6)
    expect(result.current.running).toBe(false)
  })

  it('並べ替えは先頭と末尾で動かない', async () => {
    const { result } = setup()
    await act(() =>
      result.current.addFiles([imageFile('a.png'), imageFile('b.png'), imageFile('c.png')]),
    )
    const ids = () => result.current.items.map((i) => i.file.name)

    act(() => result.current.move(result.current.items[0]!.id, -1))
    expect(ids()).toEqual(['a.png', 'b.png', 'c.png'])
    act(() => result.current.move(result.current.items[0]!.id, 1))
    expect(ids()).toEqual(['b.png', 'a.png', 'c.png'])
    act(() => result.current.move(result.current.items[2]!.id, 1))
    expect(ids()).toEqual(['b.png', 'a.png', 'c.png'])
  })

  it('保存では、並べ替えた順序で整形を依頼し、結果をファイルにする', async () => {
    const postForm = vi.fn(echo)
    const { result, post, save, picker, close } = setup(postForm)
    post.mockResolvedValue({ text: '整形した全文', failed_pages: [] })
    await act(() => result.current.addFiles([imageFile('a.png'), imageFile('b.png')]))
    await act(() => result.current.start())
    act(() => result.current.move(result.current.items[0]!.id, 1))

    let saved = false
    await act(async () => {
      saved = await result.current.saveTranscript(() => true)
    })

    expect(saved).toBe(true)
    expect(picker).toHaveBeenCalledWith(
      expect.objectContaining({
        suggestedName: expect.stringMatching(/^transcript-\d{4}-\d{2}-\d{2}\.txt$/),
      }),
    )
    expect(close).toHaveBeenCalledOnce()
    expect(post).toHaveBeenCalledWith('/api/v1/transcripts/format', {
      pages: [
        { text: '本文:b.png', failed: false },
        { text: '本文:a.png', failed: false },
      ],
      format: 'text',
    })
    expect(save).toHaveBeenCalledWith('整形した全文')
  })

  it('Markdown を選ぶと、形式を送り、整形結果を保存する', async () => {
    const { result, post, save, picker } = setup(vi.fn(echo))
    post.mockResolvedValue({ text: '## 見出し', failed_pages: [] })
    await act(() => result.current.addFiles([imageFile('a.png')]))
    await act(() => result.current.start())

    await act(async () => {
      await result.current.saveTranscript(() => true, 'markdown')
    })

    expect(post).toHaveBeenCalledWith('/api/v1/transcripts/format', {
      pages: [{ text: '本文:a.png', failed: false }],
      format: 'markdown',
    })
    expect(picker).toHaveBeenCalledWith(
      expect.objectContaining({
        suggestedName: expect.stringMatching(/\.md$/),
        types: [{ description: 'Markdown', accept: { 'text/markdown': ['.md'] } }],
      }),
    )
    expect(save).toHaveBeenCalledWith('## 見出し')
  })

  it('失敗が残っていれば確認し、断られたら送らない。承諾されたら失敗の印つきで送る', async () => {
    const postForm = vi.fn(async (_path: string, form: FormData) => {
      if ((form.get('image') as File).name === 'bad.png') {
        throw new ApiError(422, '画像が空です。')
      }
      return { text: '本文' }
    })
    const { result, post, save } = setup(postForm)
    post.mockResolvedValue({ text: '全文', failed_pages: [1] })
    await act(() => result.current.addFiles([imageFile('bad.png'), imageFile('ok.png')]))
    await act(() => result.current.start())

    const decline = vi.fn(() => false)
    await act(async () => {
      expect(await result.current.saveTranscript(decline)).toBe(false)
    })
    expect(decline).toHaveBeenCalledWith(1)
    expect(post).not.toHaveBeenCalled()
    expect(save).not.toHaveBeenCalled()

    await act(async () => {
      expect(await result.current.saveTranscript(() => true)).toBe(true)
    })
    expect(post.mock.calls[0]![1]).toEqual({
      format: 'text',
      pages: [
        { text: '', failed: true },
        { text: '本文', failed: false },
      ],
    })
  })

  it('キャンセル時は整形せず、書き込み失敗後も保存先を選び直せる', async () => {
    const { result, post, picker, save, close } = setup(echo)
    await act(() => result.current.addFiles([imageFile('a.png')]))
    await act(() => result.current.start())
    post.mockResolvedValue({ text: '本文', failed_pages: [] })
    picker.mockRejectedValueOnce(new DOMException('キャンセル', 'AbortError'))
    await act(async () => {
      expect(await result.current.saveTranscript(() => true)).toBe(false)
    })
    expect(post).not.toHaveBeenCalled()
    expect(result.current.saveError).toBeNull()
    expect(result.current.saving).toBe(false)

    save.mockRejectedValueOnce(new Error('disk full'))
    await act(async () => {
      expect(await result.current.saveTranscript(() => true)).toBe(false)
    })
    expect(result.current.saveError).toContain('空き容量')
    expect(close).not.toHaveBeenCalled()
    expect(result.current.items[0]?.status).toBe('done')

    await act(async () => {
      expect(await result.current.saveTranscript(() => true)).toBe(true)
    })
    expect(picker).toHaveBeenCalledTimes(3)
    expect(close).toHaveBeenCalledOnce()
    expect(result.current.saveError).toBeNull()
  })

  it('整形に失敗したら、理由を持ち、ファイルは保存しない', async () => {
    const { result, post, save } = setup(echo)
    post.mockRejectedValue(new ApiError(413, '本文が大きすぎます。'))
    await act(() => result.current.addFiles([imageFile('a.png')]))
    await act(() => result.current.start())

    await act(async () => {
      expect(await result.current.saveTranscript(() => true)).toBe(false)
    })

    expect(result.current.saveError).toBe('本文が大きすぎます。')
    expect(save).not.toHaveBeenCalled()
  })

  it('処理中だけ、タブを閉じる前の確認を出す', async () => {
    const gate = deferred<{ text: string }>()
    const { result } = setup(vi.fn(() => gate.promise))
    await act(() => result.current.addFiles([imageFile('a.png')]))
    const blocked = () => {
      const event = new Event('beforeunload', { cancelable: true })
      window.dispatchEvent(event)
      return event.defaultPrevented
    }
    expect(blocked()).toBe(false)

    let run!: Promise<void>
    act(() => {
      run = result.current.start()
    })
    await waitFor(() => expect(result.current.running).toBe(true))
    expect(blocked()).toBe(true)

    await act(async () => {
      gate.resolve({ text: '本文' })
      await run
    })
    expect(blocked()).toBe(false)
  })

  it('保存先が使えなくても処理は続け、警告の印を立てる', async () => {
    const store = memoryStore()
    store.put = async () => {
      throw new Error('quota')
    }
    const { result } = setup(echo, store)
    await act(() => result.current.addFiles([imageFile('a.png')]))

    await act(() => result.current.start())

    expect(result.current.items[0]!.status).toBe('done')
    expect(result.current.storageFailed).toBe(true)
  })

  it('中止すると、新しい画像を始めない', async () => {
    const gate = deferred<{ text: string }>()
    const postForm = vi.fn(() => gate.promise)
    const { result } = setup(postForm)
    await act(() =>
      result.current.addFiles(Array.from({ length: 6 }, (_, i) => imageFile(`p${i}.png`))),
    )
    let run!: Promise<void>
    act(() => {
      run = result.current.start()
    })
    await waitFor(() => expect(postForm).toHaveBeenCalledTimes(3))

    act(() => result.current.stop())
    await act(async () => {
      gate.resolve({ text: '本文' })
      await run
    })

    expect(postForm).toHaveBeenCalledTimes(3)
    expect(result.current.counts).toMatchObject({ done: 3, waiting: 3 })
  })

  it('画面を離れると、新しい画像を始めず、処理中の分は保存する', async () => {
    const gate = deferred<{ text: string }>()
    const postForm = vi.fn(() => gate.promise)
    const { result, unmount, store } = setup(postForm)
    await act(() =>
      result.current.addFiles(Array.from({ length: 6 }, (_, i) => imageFile(`p${i}.png`))),
    )
    let run!: Promise<void>
    act(() => {
      run = result.current.start()
    })
    await waitFor(() => expect(postForm).toHaveBeenCalledTimes(3))

    unmount()
    gate.resolve({ text: '本文' })
    await run

    expect(postForm).toHaveBeenCalledTimes(3)
    expect(
      await store.getMany(
        await Promise.all(['p0.png', 'p1.png', 'p2.png'].map((n) => contentKey(imageFile(n)))),
      ),
    ).toHaveProperty('size', 3)
  })
})

it('同名・同サイズ・同日時でも内容が違えばキャッシュを使わない', async () => {
  const file = (text: string) => new File([text], 'a.png', { type: 'image/png', lastModified: 1 })
  const store = memoryStore({ [await contentKey(file('A'))]: '前の本文' })
  const { result } = setup(echo, store)
  await act(() => result.current.addFiles([file('B')]))
  expect(result.current.items[0]).toMatchObject({ status: 'waiting' })
})

describe('PDF の追加', () => {
  function setupPdf(pageCount: number) {
    const pdf = fakeOpenPdf(pageCount)
    const client = fakeClient({ postForm: echo })
    const hook = renderHook(() =>
      useTranscription({ client, store: null, retry: noWait, openPdf: pdf.openPdf }),
    )
    return { ...hook, ...pdf }
  }

  beforeEach(() => {
    echo.mockClear()
  })

  it('ページごとの画像にして送る', async () => {
    const { result } = setupPdf(2)

    await act(() => result.current.addFiles([pdfFile('book.pdf')]))
    expect(result.current.converting).toBeNull()
    await act(() => result.current.start())

    expect(echo).toHaveBeenCalledTimes(2)
    expect(result.current.items.map((i) => i.text)).toEqual([
      '本文:book.pdf p.001',
      '本文:book.pdf p.002',
    ])
  })

  it('一覧にある PDF を選び直しても、変換せずに除外する', async () => {
    const { result, openPdf } = setupPdf(2)
    await act(() => result.current.addFiles([pdfFile('book.pdf')]))

    await act(() => result.current.addFiles([pdfFile('book.pdf')]))

    expect(openPdf).toHaveBeenCalledOnce()
    expect(result.current.items).toHaveLength(2)
    expect(result.current.rejected[0]!.reason).toContain('同じファイル')
  })

  it.each([
    ['入りきらない', false],
    ['開けない', true],
  ])('%s PDF を除外しても、残り 1 枚に収まる画像は追加する', async (_label, broken) => {
    const { result, openPdf } = setupPdf(2)
    if (broken) {
      openPdf.mockRejectedValueOnce(new Error('broken'))
    }
    await act(() =>
      result.current.addFiles(Array.from({ length: 999 }, (_, i) => imageFile(`p${i}.png`))),
    )

    await act(() => result.current.addFiles([pdfFile('a.pdf'), imageFile('b.png')]))

    expect(result.current.items).toHaveLength(1000)
    expect(result.current.items.at(-1)!.file.name).toBe('b.png')
    expect(result.current.rejected.map((r) => r.name)).toEqual(['a.pdf'])
  })

  it('変換中は進み具合を持ち、やめると何も追加せず、また選び直せる', async () => {
    const { result, renderPage, close } = setupPdf(3)
    const gate = deferred<Blob>()
    renderPage.mockReturnValueOnce(gate.promise)
    let adding!: Promise<void>
    act(() => {
      adding = result.current.addFiles([imageFile('a.png'), pdfFile('book.pdf')])
    })
    await waitFor(() =>
      expect(result.current.converting).toEqual({ name: 'book.pdf', page: 1, pageCount: 3 }),
    )

    await act(async () => {
      result.current.cancelConversion()
      gate.resolve(new Blob(['x'], { type: 'image/jpeg' }))
      await adding
    })

    expect(result.current.items).toEqual([])
    expect(result.current.converting).toBeNull()
    expect(renderPage).toHaveBeenCalledOnce()
    expect(close).toHaveBeenCalledOnce()

    await act(() => result.current.addFiles([pdfFile('book.pdf')]))
    expect(result.current.items).toHaveLength(3)
  })

  it('画面を離れると変換を止める', async () => {
    const { result, renderPage, unmount } = setupPdf(3)
    const gate = deferred<Blob>()
    renderPage.mockReturnValueOnce(gate.promise)
    let adding!: Promise<void>
    act(() => {
      adding = result.current.addFiles([pdfFile('book.pdf')])
    })
    await waitFor(() => expect(renderPage).toHaveBeenCalledOnce())

    unmount()
    gate.resolve(new Blob(['x'], { type: 'image/jpeg' }))
    await adding

    expect(renderPage).toHaveBeenCalledOnce()
  })
})
