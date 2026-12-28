import { onTestFinished } from 'vitest'
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router-dom'
import { Providers } from '@/app/providers'
import { MOBILE_QUERY } from '@/app/layout/use-sidebar'
import { routes } from '@/app/router'
import { createMockAuthClient, saveSession } from '@/auth'
import type { AppConfig } from '@/config'

const config: AppConfig = {
  apiMode: 'mock',
  apiBaseUrl: '',
  authMode: 'mock',
  googleClientId: '',
  googleApiKey: '',
}

function renderLoggedIn(path = '/') {
  saveSession({
    idToken: 'mock-token',
    email: 'dev@example.com',
    name: 'Dev User',
    expiresAt: Date.now() / 1000 + 3600,
  })
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(
    <Providers config={config} authClient={createMockAuthClient()}>
      <RouterProvider router={router} />
    </Providers>,
  )
  return router
}

const sidebar = () => screen.getByRole('complementary', { name: 'サイドバー' })

describe('サイドバーとレイアウト', () => {
  beforeEach(() => sessionStorage.clear())

  it('サイドバーのリンクで選んだページを本体に表示する', async () => {
    const router = renderLoggedIn()

    await userEvent.click(within(sidebar()).getByRole('link', { name: 'ナレッジ' }))

    expect(router.state.location.pathname).toBe('/knowledge/notes')
    expect(await screen.findByRole('heading', { name: 'ナレッジ' })).toBeInTheDocument()
    expect(within(sidebar()).getByRole('link', { name: '一覧・検索' })).toHaveAttribute(
      'aria-current',
      'page',
    )
    expect(within(sidebar()).getByRole('link', { name: 'ホーム' })).not.toHaveAttribute(
      'aria-current',
    )
  })

  it('選択中のリンクにも項目用の class が付き、選択の背景がリンク内に収まる', async () => {
    renderLoggedIn()

    await userEvent.click(within(sidebar()).getByRole('link', { name: 'ナレッジ' }))

    // class が文字列化した関数になると relative が外れ、選択の背景が
    // サイドバー全体を覆って他の項目を隠してしまう。
    for (const name of ['ホーム', 'ナレッジ', '検査', '設定']) {
      expect(within(sidebar()).getByRole('link', { name })).toHaveClass('relative', 'flex')
    }
  })

  it('ナレッジのサブ項目で移動し、開いている画面の項目を選択中にする', async () => {
    const router = renderLoggedIn()
    const link = (name: string) => within(sidebar()).getByRole('link', { name })

    await userEvent.click(link('新規作成'))

    expect(router.state.location.pathname).toBe('/knowledge/new/notes')
    expect(link('新規作成')).toHaveAttribute('aria-current', 'page')
    expect(link('一覧・検索')).not.toHaveAttribute('aria-current')

    await userEvent.click(link('一覧・検索'))

    expect(router.state.location.pathname).toBe('/knowledge/notes')
    expect(link('一覧・検索')).toHaveAttribute('aria-current', 'page')
    expect(link('新規作成')).not.toHaveAttribute('aria-current')
  })

  it('ナレッジの一覧で項目を選んでも、一覧を作り直さない', async () => {
    // テストではモック API が起動しないため、応答を差し替える。
    const note = { id: 'note-1', title: 'ノート', kind: '主張', updated_at: null }
    const detail = { ...note, body: '本文', references: [], tags: [], related_notes: [] }
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) =>
      Response.json(String(input).endsWith('/note-1') ? detail : { notes: [note], tags: [] }),
    )
    onTestFinished(() => {
      vi.restoreAllMocks()
    })
    const router = renderLoggedIn('/knowledge/notes')
    const list = await screen.findByRole('list', { name: '一覧' })

    await userEvent.click(within(list).getByRole('link', { name: /ノート/ }))

    expect(router.state.location.pathname).toBe('/knowledge/notes/note-1')
    // 作り直すと、一覧のスクロール位置が先頭に戻る。
    expect(screen.getByRole('list', { name: '一覧' })).toBe(list)
  })

  it('折りたたんでも新規作成のアイコンだけは出し、そこから作成ページへ移動できる', async () => {
    const router = renderLoggedIn('/knowledge/notes')
    const link = (name: string) => within(sidebar()).getByRole('link', { name })
    await userEvent.click(screen.getByRole('button', { name: 'サイドバーを閉じる' }))

    expect(within(sidebar()).queryByRole('link', { name: '一覧・検索' })).not.toBeInTheDocument()
    expect(link('ナレッジ')).toHaveAttribute('aria-current', 'page')

    await userEvent.click(link('新規作成'))

    expect(router.state.location.pathname).toBe('/knowledge/new/notes')
    expect(link('新規作成')).toHaveAttribute('aria-current', 'page')
    expect(link('ナレッジ')).not.toHaveAttribute('aria-current', 'page')
  })

  it.each([
    ['展開した', false],
    ['折りたたんだ', true],
  ])('%sサイドバーの新規作成は、ナレッジの検索条件を引き継ぐ', async (_, collapse) => {
    const search = `?${new URLSearchParams({ q: '睡眠', tag: '健康' })}`
    const router = renderLoggedIn(`/knowledge/notes${search}`)
    if (collapse) {
      await userEvent.click(screen.getByRole('button', { name: 'サイドバーを閉じる' }))
    }

    await userEvent.click(within(sidebar()).getByRole('link', { name: '新規作成' }))

    expect(router.state.location.pathname).toBe('/knowledge/new/notes')
    expect(router.state.location.search).toBe(search)
    expect(screen.getByRole('link', { name: '一覧に戻る' })).toHaveAttribute(
      'href',
      `/knowledge/notes${search}`,
    )
  })

  it('ナレッジ以外の画面の検索条件は、新規作成に引き継がない', async () => {
    const router = renderLoggedIn('/settings?q=other')

    await userEvent.click(within(sidebar()).getByRole('link', { name: '新規作成' }))

    expect(router.state.location.pathname).toBe('/knowledge/new/notes')
    expect(router.state.location.search).toBe('')
  })

  it('開閉ボタンでサイドバーを折りたたみ、再び展開できる', async () => {
    renderLoggedIn()
    expect(sidebar()).toHaveAttribute('data-state', 'expanded')

    await userEvent.click(screen.getByRole('button', { name: 'サイドバーを閉じる' }))

    expect(sidebar()).toHaveAttribute('data-state', 'collapsed')
    const openButton = screen.getByRole('button', { name: 'サイドバーを開く' })
    expect(openButton).toHaveAttribute('aria-expanded', 'false')
    // 折りたたんでもアイコンのリンクから移動できる。
    expect(within(sidebar()).getByRole('link', { name: '検査' })).toBeInTheDocument()

    await userEvent.click(openButton)

    expect(sidebar()).toHaveAttribute('data-state', 'expanded')
  })

  it('Ctrl+B でサイドバーを開閉できる', async () => {
    renderLoggedIn()

    await userEvent.keyboard('{Control>}b{/Control}')

    expect(sidebar()).toHaveAttribute('data-state', 'collapsed')
  })

  it.each([
    ['input', () => document.createElement('input')],
    ['textarea', () => document.createElement('textarea')],
    [
      'contenteditable',
      () => {
        const div = document.createElement('div')
        div.setAttribute('contenteditable', 'true')
        div.tabIndex = 0
        return div
      },
    ],
  ])('%s の中の Ctrl+B ではサイドバーを開閉しない', async (_, create) => {
    renderLoggedIn()
    const field = create()
    document.body.append(field)
    field.focus()

    await userEvent.keyboard('{Control>}b{/Control}')

    expect(sidebar()).toHaveAttribute('data-state', 'expanded')
    field.remove()
  })

  it('日本語の変換中の Ctrl+B ではサイドバーを開閉しない', () => {
    renderLoggedIn()

    fireEvent.keyDown(document.body, { key: 'b', ctrlKey: true, isComposing: true })

    expect(sidebar()).toHaveAttribute('data-state', 'expanded')
  })

  it('開閉状態を再表示後も保つ', async () => {
    renderLoggedIn()
    await userEvent.click(screen.getByRole('button', { name: 'サイドバーを閉じる' }))
    cleanup()

    renderLoggedIn()

    expect(sidebar()).toHaveAttribute('data-state', 'collapsed')
  })

  it('テーマを切り替えるとダークモードになり、設定を保つ', async () => {
    renderLoggedIn()

    await userEvent.click(within(sidebar()).getByRole('button', { name: 'ダークモードにする' }))

    expect(document.documentElement).toHaveClass('dark')
    expect(localStorage.getItem('ontology.theme')).toBe('dark')
    expect(
      within(sidebar()).getByRole('button', { name: 'ライトモードにする' }),
    ).toBeInTheDocument()
  })

  it('設定画面でテーマを選べる', async () => {
    renderLoggedIn('/settings')

    await userEvent.click(screen.getByRole('radio', { name: 'ダーク' }))

    expect(screen.getByRole('radio', { name: 'ダーク' })).toHaveAttribute('aria-checked', 'true')
    expect(document.documentElement).toHaveClass('dark')

    await userEvent.click(screen.getByRole('radio', { name: 'ライト' }))

    expect(document.documentElement).not.toHaveClass('dark')
  })
})

/**
 * 画面幅を差し替える。jsdom には matchMedia がないので、狭い画面の条件だけ
 * 当てはまるように偽物を置き、resize で幅の変化を通知する。
 */
function mockViewport({ mobile }: { mobile: boolean }) {
  const listeners = new Set<(event: { matches: boolean }) => void>()
  let isMobile = mobile
  const matchMedia = (query: string) => ({
    media: query,
    get matches() {
      return query === MOBILE_QUERY && isMobile
    },
    addEventListener: (_: string, listener: (event: { matches: boolean }) => void) =>
      listeners.add(listener),
    removeEventListener: (_: string, listener: (event: { matches: boolean }) => void) =>
      listeners.delete(listener),
  })
  Object.defineProperty(window, 'matchMedia', {
    configurable: true,
    writable: true,
    value: matchMedia,
  })
  return {
    resize({ mobile: next }: { mobile: boolean }) {
      isMobile = next
      act(() => listeners.forEach((listener) => listener({ matches: false })))
    },
  }
}

const drawer = () => screen.queryByRole('dialog', { name: 'メニュー' })
const openDrawer = () => userEvent.click(screen.getByRole('button', { name: 'メニューを開く' }))

describe('狭い画面のサイドバー', () => {
  beforeEach(() => sessionStorage.clear())
  afterEach(() => {
    Reflect.deleteProperty(window, 'matchMedia')
    document.documentElement.style.overflow = ''
  })

  it('初期状態ではサイドバーを隠し、開くボタンだけを出す', () => {
    mockViewport({ mobile: true })
    renderLoggedIn()

    expect(screen.queryByRole('complementary', { name: 'サイドバー' })).not.toBeInTheDocument()
    expect(drawer()).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'メニューを開く' })).toHaveAttribute(
      'aria-expanded',
      'false',
    )
  })

  it('開くとドロワーを重ねて表示し、本体を操作できなくする', async () => {
    mockViewport({ mobile: true })
    renderLoggedIn()

    await openDrawer()

    const dialog = drawer()
    expect(dialog).toHaveAttribute('aria-modal', 'true')
    // 狭い画面ではラベルも見せる。
    expect(within(dialog!).getByText('ナレッジ')).toBeInTheDocument()
    expect(within(dialog!).getByRole('link', { name: 'ホーム' })).toHaveFocus()
    expect(screen.getByRole('main').parentElement).toHaveAttribute('inert')
    expect(document.documentElement.style.overflow).toBe('hidden')
  })

  it('リンクを選ぶとページを移動してドロワーを閉じ、フォーカスを開くボタンに戻す', async () => {
    mockViewport({ mobile: true })
    const router = renderLoggedIn()
    await openDrawer()

    await userEvent.click(within(drawer()!).getByRole('link', { name: 'ナレッジ' }))

    expect(router.state.location.pathname).toBe('/knowledge/notes')
    await waitFor(() => expect(drawer()).not.toBeInTheDocument())
    expect(screen.getByRole('main').parentElement).not.toHaveAttribute('inert')
    expect(document.documentElement.style.overflow).toBe('')
    expect(screen.getByRole('button', { name: 'メニューを開く' })).toHaveFocus()
  })

  it.each([
    ['背景を押す', () => userEvent.click(screen.getByTestId('sidebar-overlay'))],
    ['Esc を押す', () => userEvent.keyboard('{Escape}')],
    [
      '閉じるボタンを押す',
      () => userEvent.click(within(drawer()!).getByRole('button', { name: 'メニューを閉じる' })),
    ],
    ['Ctrl+B を押す', () => userEvent.keyboard('{Control>}b{/Control}')],
  ])('%s とドロワーを閉じる', async (_, close) => {
    mockViewport({ mobile: true })
    renderLoggedIn()
    await openDrawer()

    await close()

    await waitFor(() => expect(drawer()).not.toBeInTheDocument())
  })

  it('ユーザーメニューを Esc で閉じても、ドロワーは開いたまま', async () => {
    mockViewport({ mobile: true })
    renderLoggedIn()
    await openDrawer()
    await userEvent.click(within(drawer()!).getByRole('button', { name: 'ユーザーメニュー' }))
    expect(await screen.findByRole('menu')).toBeInTheDocument()

    await userEvent.keyboard('{Escape}')

    await waitFor(() => expect(screen.queryByRole('menu')).not.toBeInTheDocument())
    expect(drawer()).toBeInTheDocument()
  })

  it('画面が広くなるとドロワーを閉じ、通常のサイドバーに戻す', async () => {
    const viewport = mockViewport({ mobile: true })
    renderLoggedIn()
    await openDrawer()

    viewport.resize({ mobile: false })

    await waitFor(() => expect(drawer()).not.toBeInTheDocument())
    expect(sidebar()).toHaveAttribute('data-state', 'expanded')

    // 再び狭くしても、ドロワーは閉じた状態から始まる。
    viewport.resize({ mobile: true })
    expect(drawer()).not.toBeInTheDocument()
  })

  it('ドロワーの開閉は、広い画面の開閉状態として保存しない', async () => {
    mockViewport({ mobile: true })
    renderLoggedIn()

    await openDrawer()
    await userEvent.keyboard('{Escape}')

    expect(localStorage.getItem('ontology.sidebar.expanded')).toBe('true')
  })
})
