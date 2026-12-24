import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { ApiClientContext, createHttpClient } from '@/api'
import { RevisionPage } from '@/features/revision'
import { key, load, revise } from '@/features/revision/document'

const initial = {
  name: 'sample.txt',
  base: 0,
  draft: 'えー、本文',
  versions: [{ label: '原文', text: 'えー、本文' }],
  instruction: '相槌を削除',
}
const client = createHttpClient({ baseUrl: '', getToken: () => null })
afterEach(() => {
  sessionStorage.clear()
  vi.restoreAllMocks()
})
it('AI修正・直接編集・再修正・復元・クリア', async () => {
  sessionStorage.setItem(key, JSON.stringify(initial))
  const post = vi
    .spyOn(client, 'post')
    .mockResolvedValueOnce({ text: '本文' })
    .mockResolvedValueOnce({ text: '校正版' })
  render(
    <ApiClientContext.Provider value={client}>
      <RevisionPage />
    </ApiClientContext.Provider>,
  )
  const click = (name: string) => fireEvent.click(screen.getByRole('button', { name }))
  click('AIで修正')
  await screen.findByDisplayValue('本文')
  expect(screen.getByText('えー、').tagName).toBe('DEL')
  fireEvent.change(screen.getByLabelText('修正後'), { target: { value: '編集版' } })
  click('AIで再修正')
  await screen.findByDisplayValue('校正版')
  expect(post.mock.calls[1]?.[1]).toMatchObject({ text: '編集版' })
  fireEvent.change(screen.getByRole('combobox'), { target: { value: '0' } })
  click('この版に戻す')
  expect(load()?.versions.map((v) => v.text)).toEqual([
    'えー、本文',
    '本文',
    '編集版',
    '校正版',
    'えー、本文',
  ])
  vi.spyOn(window, 'confirm').mockReturnValue(true)
  click('クリア')
  await waitFor(() => expect(load()).toBeNull())
})
it('段落境界で分割し、改行を保存', async () => {
  const post = vi.spyOn(client, 'post').mockResolvedValue({ text: '文' })
  expect(
    await revise(
      client,
      { ...initial, draft: '先頭\n\n' + 'あ'.repeat(8000) },
      new AbortController().signal,
    ),
  ).toBe('文\n\n文')
  expect(post).toHaveBeenCalledTimes(2)
})

it('読み込んだ本文をクリアした後に遅い応答を反映しない', async () => {
  let resolve!: (value: unknown) => void
  const pending = new Promise((r) => {
    resolve = r
  })
  const post = vi.spyOn(client, 'post').mockReturnValue(pending)
  render(
    <ApiClientContext.Provider value={client}>
      <RevisionPage />
    </ApiClientContext.Provider>,
  )
  const file = new File(['原文'], 'sample.txt')
  Object.defineProperty(file, 'arrayBuffer', {
    value: async () => new TextEncoder().encode('原文').buffer,
  })
  fireEvent.drop(screen.getByText('テキストファイルをドロップ'), {
    dataTransfer: { files: [file] },
  })
  fireEvent.click(await screen.findByRole('button', { name: 'AIで修正' }))
  vi.spyOn(window, 'confirm').mockReturnValue(true)
  fireEvent.click(screen.getByRole('button', { name: 'クリア' }))
  expect(post.mock.calls[0]?.[2]?.aborted).toBe(true)
  resolve({ text: '遅い応答' })
  await pending
  await waitFor(() => expect(load()).toBeNull())
  expect(screen.queryByLabelText('修正後')).toBeNull()
})
