import 'fake-indexeddb/auto'
import { mockMarkdown } from '@/api/mocks/mock-markdown'
import { render, screen, fireEvent } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ApiClientContext, createHttpClient, ApiError } from '@/api'
import { MarkdownConversionPage } from '@/features/markdown-conversion'
import { downloadText } from '@/shared/lib/download-text'

vi.mock('@/shared/lib/download-text', () => ({ downloadText: vi.fn() }))

function setup() {
  const client = createHttpClient({ baseUrl: '', getToken: () => null })
  const post = vi.spyOn(client, 'postForm')
  render(
    <ApiClientContext.Provider value={client}>
      <MarkdownConversionPage owner="test" />
    </ApiClientContext.Provider>,
  )
  return {
    post,
    user: userEvent.setup(),
    input: screen.getByLabelText('書籍テキスト'),
    button: screen.getByRole('button', { name: 'Markdownに変換する' }),
  }
}

test('変換結果を確認し、Markdownを元の名前でダウンロードできる', async () => {
  const { user, input, button, post } = setup()
  const file = new File(['本文'], '本.txt')
  post.mockResolvedValue({
    status: 'success',
    file_name: '本.md',
    markdown: '## 序章\n<script>test</script>',
    chapters: [{ id: 1, title: '序章', start_line: 1, end_line: 1 }],
    candidate_count: 1,
    llm_calls: 1,
    warnings: [],
    archived: true,
  })
  await user.upload(input, file)
  await user.click(button)
  expect(post).toHaveBeenCalledWith('/api/v1/markdown-conversions', expect.any(FormData))
  expect(post.mock.calls[0]?.[1].get('file')).toBe(file)
  expect(await screen.findByText('序章')).toBeVisible()
  expect(screen.getByText(/保存済み/)).toBeVisible()
  await user.click(screen.getByText('Markdownプレビュー'))
  expect(screen.getAllByText(/<script>/).at(-1)).toBeVisible()
  await user.click(screen.getByRole('button', { name: 'Markdownをダウンロード' }))
  expect(downloadText).toHaveBeenCalledWith('## 序章\n<script>test</script>', '本.md')
})

test('不正なファイルを拒否し、失敗時に再試行できる', async () => {
  const { user, input, button, post } = setup()
  fireEvent.drop(screen.getByText('ファイルを選択'), {
    dataTransfer: { files: [new File(['x'], 'x.pdf')] },
  })
  expect(screen.getByRole('alert')).toBeVisible()
  expect(button).toBeDisabled()
  post.mockRejectedValueOnce(new ApiError(502, '判定失敗')).mockResolvedValueOnce({
    status: 'review_required',
    chapters: [],
    warnings: ['候補なし'],
    markdown: null,
    candidate_count: 0,
  })
  await user.upload(input, new File(['x'], 'a.txt'))
  await user.click(button)
  expect(await screen.findByText('判定失敗')).toBeVisible()
  await user.click(button)
  expect(await screen.findByText('候補なし')).toBeVisible()
  expect(screen.queryByText('Markdownをダウンロード')).toBeNull()
})

test('モックでもページ情報を残して同じ行の見出しを変換する', () => {
  const result = mockMarkdown('ページ8/224.3%第1章 話す技術\n第2章は、解説です。')
  expect(result.markdown).toBe('ページ8/224.3%\n\n## 第1章 話す技術\n第2章は、解説です。')
})
