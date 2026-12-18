import { contentKey } from '@/features/transcription/lib/accept-files'
import 'fake-indexeddb/auto'
import { AuthProvider, useAuth } from '@/app/providers/AuthProvider'
import { createMockAuthClient, saveSession, loadSession } from '@/auth'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ApiClientContext } from '@/api'
import { TranscriptionPage, createIndexedDbResultStore } from '@/features/transcription'
import { fakeClient, imageFile } from './helpers'

const createObjectURL = vi.fn(() => 'blob:fake')
const revokeObjectURL = vi.fn()

beforeEach(() => {
  URL.createObjectURL = createObjectURL
  URL.revokeObjectURL = revokeObjectURL
  createObjectURL.mockClear()
  revokeObjectURL.mockClear()
})

function renderPage(client = fakeClient()) {
  saveSession({
    idToken: 'test',
    name: 'Test',
    email: 'test@example.com',
    expiresAt: Date.now() / 1000 + 3600,
  })
  render(
    <ApiClientContext.Provider value={client}>
      <AuthProvider authClient={createMockAuthClient()} verifySession={async () => {}}>
        <TranscriptionPage />
      </AuthProvider>
    </ApiClientContext.Provider>,
  )
  return client
}

// ファイル選択の accept は、ドロップでは効かないため、ここでは適用しない。
const upload = (files: File[]) =>
  userEvent.setup({ applyAccept: false }).upload(screen.getByTestId('image-input'), files)

describe('文字起こしの画面', () => {
  it('画像を選ぶと、自然順の一覧と開始ボタンが出る', async () => {
    renderPage()

    await upload([imageFile('p10.png', { modified: 10 }), imageFile('p2.png', { modified: 2 })])

    const list = screen.getByRole('list', { name: '画像の一覧' })
    expect(
      within(list)
        .getAllByRole('listitem')
        .map((li) => li.textContent),
    ).toEqual([expect.stringContaining('p2.png'), expect.stringContaining('p10.png')])
    expect(screen.getByRole('button', { name: /文字起こしを開始/ })).toBeEnabled()
  })

  it('対象外と大きすぎる画像は、理由つきで除外する', async () => {
    renderPage()

    await upload([
      imageFile('a.heic', { type: 'image/heic' }),
      imageFile('big.png', { size: 5 * 1024 * 1024 + 1 }),
      imageFile('ok.png'),
    ])

    const alert = screen.getByRole('alert')
    expect(alert).toHaveTextContent('2 件を追加できませんでした')
    expect(alert).toHaveTextContent('a.heic')
    expect(alert).toHaveTextContent('big.png')
    const list = screen.getByRole('list', { name: '画像の一覧' })
    expect(within(list).getAllByRole('listitem')).toHaveLength(1)
  })

  it('下へボタンで並べ替えられ、先頭の上へボタンは使えない', async () => {
    renderPage()
    await upload([imageFile('a.png'), imageFile('b.png')])

    expect(screen.getByRole('button', { name: 'a.png を上へ' })).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'a.png を下へ' }))

    const names = screen.getAllByRole('listitem').map((li) => li.textContent)
    expect(names[0]).toContain('b.png')
    expect(names[1]).toContain('a.png')
  })

  it('1000 枚を追加しても、描画するのは見えている範囲の行だけ', async () => {
    renderPage()
    const files = Array.from({ length: 1000 }, (_, i) => imageFile(`p${i}.png`, { modified: i }))

    await upload(files)

    expect(screen.getByText(/1000 枚中 0 枚を処理済み/)).toBeInTheDocument()
    expect(screen.getAllByRole('listitem').length).toBeLessThan(40)
  })

  it('処理して保存するまでを通す。失敗が残っていれば確認を出す', async () => {
    const postForm = vi.fn(async (_path: string, form: FormData) => {
      const name = (form.get('image') as File).name
      if (name === 'bad.png') {
        const { ApiError } = await import('@/api')
        throw new ApiError(422, '画像が空です。')
      }
      return { text: `本文 ${name}` }
    })
    const post = vi.fn().mockResolvedValue({ text: '整形した全文', failed_pages: [1] })
    renderPage(fakeClient({ postForm, post }))
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(true)
    vi.spyOn(window, 'prompt').mockReturnValue('読書記録')
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    await upload([imageFile('bad.png'), imageFile('ok.png')])

    await userEvent.click(screen.getByRole('button', { name: /文字起こしを開始/ }))
    await waitFor(() => expect(screen.getByText(/2 枚中 2 枚を処理済み/)).toBeInTheDocument(), {
      timeout: 3000,
    })
    expect(screen.getByText(/完了 1、失敗 1/)).toBeInTheDocument()
    expect(screen.getByText(/画像が空です/)).toBeInTheDocument()

    // 処理が終わるまで保存は使えない。
    const saveButton = screen.getByRole('button', { name: /ファイルを保存/ })
    await waitFor(() => expect(saveButton).toBeEnabled(), { timeout: 3000 })
    await userEvent.selectOptions(screen.getByLabelText('保存形式'), 'markdown')
    await userEvent.click(saveButton)

    await waitFor(() => expect(click).toHaveBeenCalledOnce(), { timeout: 3000 })
    expect(confirm).toHaveBeenCalledWith(expect.stringContaining('1 枚'))
    expect((click.mock.contexts[0] as HTMLAnchorElement).download).toBe('読書記録.md')
    expect(post).toHaveBeenCalledWith('/api/v1/transcripts/format', {
      pages: [
        { text: '', failed: true },
        { text: '本文 ok.png', failed: false },
      ],
      format: 'markdown',
    })
    confirm.mockRestore()
    click.mockRestore()
  })

  it('開始の確認を断ると、何も送らない', async () => {
    const postForm = vi.fn()
    renderPage(fakeClient({ postForm }))
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false)
    await upload([imageFile('a.png'), imageFile('b.png')])

    await userEvent.click(screen.getByRole('button', { name: /文字起こしを開始/ }))

    expect(confirm).toHaveBeenCalledWith(expect.stringContaining('2 枚'))
    expect(confirm).toHaveBeenCalledWith(expect.stringContaining('$0.003'))
    expect(postForm).not.toHaveBeenCalled()
    expect(screen.getByText(/2 枚中 0 枚を処理済み/)).toBeInTheDocument()
    confirm.mockRestore()
  })

  it('失敗した画像の再試行でも確認し、断ると送り直さない', async () => {
    const { ApiError } = await import('@/api')
    const postForm = vi.fn().mockRejectedValue(new ApiError(422, '画像が空です。'))
    renderPage(fakeClient({ postForm }))
    const confirm = vi.spyOn(window, 'confirm').mockReturnValueOnce(true).mockReturnValue(false)
    await upload([imageFile('a.png')])
    await userEvent.click(screen.getByRole('button', { name: /文字起こしを開始/ }))
    const retryButton = screen.getByRole('button', { name: /失敗した画像を再試行/ })
    await waitFor(() => expect(retryButton).toBeEnabled())

    await userEvent.click(retryButton)

    expect(confirm).toHaveBeenCalledTimes(2)
    expect(postForm).toHaveBeenCalledOnce()
    confirm.mockRestore()
  })

  it('処理中は注意を出し、保存と一覧のクリアは使えない', async () => {
    let finish!: (value: { text: string }) => void
    const postForm = vi.fn(() => new Promise<{ text: string }>((resolve) => (finish = resolve)))
    renderPage(fakeClient({ postForm }))
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(true)
    await upload([imageFile('a.png')])

    await userEvent.click(screen.getByRole('button', { name: /文字起こしを開始/ }))

    expect(await screen.findByText(/タブやブラウザを閉じないでください/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /ファイルを保存/ })).toBeDisabled()
    expect(screen.getByRole('button', { name: /一覧をクリア/ })).toBeDisabled()
    expect(screen.getByRole('button', { name: /中止/ })).toBeEnabled()

    finish({ text: '本文' })
    await waitFor(() =>
      expect(screen.queryByText(/タブやブラウザを閉じないでください/)).not.toBeInTheDocument(),
    )
    confirm.mockRestore()
  })

  it('一覧をクリアすると、一覧が空になる', async () => {
    renderPage()
    await upload([imageFile('a.png')])

    await userEvent.click(screen.getByRole('button', { name: /一覧をクリア/ }))

    expect(screen.queryByRole('list', { name: '画像の一覧' })).not.toBeInTheDocument()
  })
})

it('初期状態では保存せず、オンにしてからオフに戻すと保存領域を破棄する', async () => {
  renderPage()
  const checkbox = screen.getByRole('checkbox', { name: /一時保存/ })
  expect(checkbox).not.toBeChecked()
  await userEvent.click(checkbox)
  expect(checkbox).toBeChecked()
  expect(screen.getByRole('button', { name: /保存した結果を削除/ })).toBeEnabled()
  await userEvent.click(checkbox)
  expect(checkbox).not.toBeChecked()
})

function Logout() {
  const { signOut } = useAuth()
  return <button onClick={signOut}>ログアウト</button>
}

it('再読み込みで本文を復元でき、ログアウトで保存済みの本文が消える', async () => {
  const expiresAt = Date.now() / 1000 + 3600
  const scope = crypto.randomUUID()
  saveSession({
    idToken: 'test',
    name: 'Test',
    email: 'test@example.com',
    expiresAt,
    transcriptionScope: scope,
  })
  const store = createIndexedDbResultStore(scope, expiresAt * 1000)
  const image = imageFile('page.png')
  await store.put(await contentKey(image), '本文')
  render(
    <ApiClientContext.Provider value={fakeClient()}>
      <AuthProvider authClient={createMockAuthClient()} verifySession={async () => {}}>
        <TranscriptionPage />
        <Logout />
      </AuthProvider>
    </ApiClientContext.Provider>,
  )
  await upload([image])
  expect(await screen.findByText(/完了 1、失敗 0/)).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'ログアウト' }))
  expect(loadSession()).toBeNull()
  const key = await contentKey(image)
  await waitFor(async () => expect((await store.getMany([key])).size).toBe(0))
})
