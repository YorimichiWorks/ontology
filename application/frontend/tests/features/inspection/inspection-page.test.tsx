import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ApiClientContext, ApiError } from '@/api'
import type { HttpClient } from '@/api'
import { InspectionPage } from '@/features/inspection'
import { PAGE_SIZE } from '@/features/inspection/components/RuleFindings'
import type { Finding, InspectionResult } from '@/features/inspection/types'

const GENERATED_AT = '2026-12-15T01:02:03+00:00'

function result(findings: Finding[]): InspectionResult {
  return { generated_at: GENERATED_AT, counts: { notes: 12, sources: 3, tags: 4 }, findings }
}

const unusedTag = (name: string): Finding => ({
  rule: 'unused-tag',
  severity: 'warning',
  targets: [name],
  message: '使われていないタグ',
})
const duplicateId: Finding = {
  rule: 'duplicate-id',
  severity: 'error',
  targets: ['note-1'],
  message: 'Note の id が 2 件のノードで重複',
}

function renderPage(post: HttpClient['post']) {
  const client = { post } as HttpClient
  const queryClient = new QueryClient()
  render(
    <QueryClientProvider client={queryClient}>
      <ApiClientContext.Provider value={client}>
        <InspectionPage />
      </ApiClientContext.Provider>
    </QueryClientProvider>,
  )
}

const clickCheck = () => userEvent.click(screen.getByRole('button', { name: 'チェック' }))

describe('検査の画面', () => {
  it('開いただけでは検査せず、チェックを押すと実行する', async () => {
    const post = vi.fn().mockResolvedValue(result([]))
    renderPage(post)

    expect(screen.getByText(/「チェック」を押すと/)).toBeInTheDocument()
    expect(post).not.toHaveBeenCalled()

    await clickCheck()

    expect(post).toHaveBeenCalledWith('/api/v1/inspections')
    expect(await screen.findByText('問題は見つかりませんでした。')).toBeInTheDocument()
  })

  it('実行中はボタンを押せず、件数と指摘を表示する', async () => {
    let resolve!: (value: InspectionResult) => void
    const post = vi.fn(() => new Promise<InspectionResult>((r) => (resolve = r)))
    renderPage(post as unknown as HttpClient['post'])

    await clickCheck()
    expect(screen.getByRole('button', { name: 'チェック中…' })).toBeDisabled()

    resolve(result([duplicateId, unusedTag('睡眠'), unusedTag('読書')]))

    const checked = await screen.findByLabelText('検査した件数')
    expect(within(checked).getByText('12')).toBeInTheDocument()
    const bySeverity = screen.getByLabelText('指摘の件数')
    expect(within(bySeverity).getByText('エラー').nextSibling).toHaveTextContent('1')
    expect(within(bySeverity).getByText('警告').nextSibling).toHaveTextContent('2')
    expect(within(bySeverity).getByText('情報').nextSibling).toHaveTextContent('0')
    const list = screen.getByRole('list', { name: 'ルールごとの件数' })
    expect(
      within(list)
        .getAllByRole('listitem')
        .map((li) => li.textContent),
    ).toEqual(['ID の重複1', '使われていないタグ2'])
    expect(screen.getByRole('button', { name: 'チェック' })).toBeEnabled()
  })

  it('重要度で絞り込める', async () => {
    renderPage(vi.fn().mockResolvedValue(result([duplicateId, unusedTag('睡眠')])))
    await clickCheck()
    await screen.findByLabelText('指摘の件数')

    await userEvent.click(screen.getByRole('button', { name: '警告' }))

    const list = screen.getByRole('list', { name: 'ルールごとの件数' })
    expect(within(list).getAllByRole('listitem')).toHaveLength(1)
    expect(within(list).getByText('使われていないタグ')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: '情報' }))
    expect(screen.getByText('この重要度の指摘はありません。')).toBeInTheDocument()
  })

  it('指摘が多いときは、一定件数ずつ表示する', async () => {
    const many = Array.from({ length: PAGE_SIZE + 5 }, (_, i) => unusedTag(`tag-${i}`))
    renderPage(vi.fn().mockResolvedValue(result(many)))
    await clickCheck()
    const section = await screen.findByLabelText('指摘の一覧')

    expect(within(section).getAllByRole('listitem', { hidden: true })).toHaveLength(PAGE_SIZE)

    await userEvent.click(
      within(section).getByRole('button', { name: /さらに表示\(残り 5 件\)/, hidden: true }),
    )

    expect(within(section).getAllByRole('listitem', { hidden: true })).toHaveLength(PAGE_SIZE + 5)
    expect(
      within(section).queryByRole('button', { name: /さらに表示/, hidden: true }),
    ).not.toBeInTheDocument()
  })

  it('失敗したら理由を表示し、もう一度押せる', async () => {
    const post = vi
      .fn()
      .mockRejectedValueOnce(
        new ApiError(503, '検査に失敗しました。時間をおいて再試行してください。'),
      )
      .mockResolvedValueOnce(result([]))
    renderPage(post)

    await clickCheck()

    expect(await screen.findByRole('alert')).toHaveTextContent('検査に失敗しました。')

    await clickCheck()

    await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument())
    expect(screen.getByText('問題は見つかりませんでした。')).toBeInTheDocument()
  })

  it('通信できないときは接続の確認を促す', async () => {
    renderPage(vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))

    await clickCheck()

    expect(await screen.findByRole('alert')).toHaveTextContent('通信に失敗しました。')
  })
})
