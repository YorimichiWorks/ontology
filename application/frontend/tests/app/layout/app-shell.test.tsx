import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router-dom'
import { Providers } from '@/app/providers'
import { routes } from '@/app/router'
import { createMockAuthClient, saveSession } from '@/auth'
import type { AppConfig } from '@/config'

const config: AppConfig = {
  apiMode: 'mock',
  apiBaseUrl: '',
  authMode: 'mock',
  googleClientId: '',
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

    await userEvent.click(within(sidebar()).getByRole('link', { name: '検索' }))

    expect(router.state.location.pathname).toBe('/search')
    expect(await screen.findByRole('heading', { name: '検索' })).toBeInTheDocument()
    expect(within(sidebar()).getByRole('link', { name: '検索' })).toHaveAttribute(
      'aria-current',
      'page',
    )
    expect(within(sidebar()).getByRole('link', { name: 'ホーム' })).not.toHaveAttribute(
      'aria-current',
    )
  })

  it('選択中のリンクにも項目用の class が付き、選択の背景がリンク内に収まる', async () => {
    renderLoggedIn()

    await userEvent.click(within(sidebar()).getByRole('link', { name: '検索' }))

    // class が文字列化した関数になると relative が外れ、選択の背景が
    // サイドバー全体を覆って他の項目を隠してしまう。
    for (const name of ['ホーム', '検索', 'グラフ', '設定']) {
      expect(within(sidebar()).getByRole('link', { name })).toHaveClass('relative', 'flex')
    }
  })

  it('開閉ボタンでサイドバーを折りたたみ、再び展開できる', async () => {
    renderLoggedIn()
    expect(sidebar()).toHaveAttribute('data-state', 'expanded')

    await userEvent.click(screen.getByRole('button', { name: 'サイドバーを閉じる' }))

    expect(sidebar()).toHaveAttribute('data-state', 'collapsed')
    const openButton = screen.getByRole('button', { name: 'サイドバーを開く' })
    expect(openButton).toHaveAttribute('aria-expanded', 'false')
    // 折りたたんでもアイコンのリンクから移動できる。
    expect(within(sidebar()).getByRole('link', { name: 'グラフ' })).toBeInTheDocument()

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
