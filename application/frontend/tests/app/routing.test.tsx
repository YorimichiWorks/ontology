import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router-dom'
import { Providers } from '@/app/providers'
import { routes } from '@/app/router'
import { createMockAuthClient } from '@/auth'
import type { AppConfig } from '@/config'

const config: AppConfig = {
  apiMode: 'mock',
  apiBaseUrl: '',
  authMode: 'mock',
  googleClientId: '',
  googleApiKey: '',
}

function renderAt(path: string) {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(
    <Providers config={config} authClient={createMockAuthClient()}>
      <RouterProvider router={router} />
    </Providers>,
  )
  return router
}

const login = () => userEvent.click(screen.getByRole('button', { name: 'モックでログイン' }))

/** ログインの確認(GET /api/v1/me)の応答を差し替える。 */
function stubMe(status: number) {
  const fetchMock = vi.fn<typeof fetch>(async () => Response.json({}, { status }))
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

describe('ルーティングと認証ガード', () => {
  beforeEach(() => {
    sessionStorage.clear()
    stubMe(200)
  })
  afterEach(() => vi.unstubAllGlobals())

  it('未ログインで保護された画面を開くとログイン画面へ送る', () => {
    const router = renderAt('/')

    expect(router.state.location.pathname).toBe('/login')
    expect(screen.getByRole('heading', { name: 'ログイン' })).toBeInTheDocument()
  })

  it('ログインすると元の画面へ戻る', async () => {
    const router = renderAt('/')

    await login()

    expect(await screen.findByRole('heading', { name: 'ホーム' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/')
  })

  it('ログアウトするとログイン画面へ戻る', async () => {
    const router = renderAt('/')
    await login()

    await userEvent.click(await screen.findByRole('button', { name: 'ユーザーメニュー' }))
    await userEvent.click(await screen.findByRole('menuitem', { name: 'ログアウト' }))

    expect(router.state.location.pathname).toBe('/login')
    expect(sessionStorage.length).toBe(0)
  })

  it('存在しないパスでは 404 の画面を表示する', async () => {
    renderAt('/')
    await login()
    await screen.findByRole('heading', { name: 'ホーム' })

    const router = renderAt('/no-such-page')

    expect(router.state.location.pathname).toBe('/no-such-page')
    expect(screen.getByRole('heading', { name: 'ページが見つかりません' })).toBeInTheDocument()
  })

  it('トークンを付けてログインできるかを確認する', async () => {
    const fetchMock = stubMe(200)
    renderAt('/')

    await login()

    await screen.findByRole('heading', { name: 'ホーム' })
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/me',
      expect.objectContaining({
        headers: expect.objectContaining({ Authorization: 'Bearer mock-token' }),
      }),
    )
  })

  it.each([
    [403, 'このアカウントは利用できません。'],
    [401, 'ログインに失敗しました。'],
    [500, '確認できませんでした。もう一度お試しください。'],
  ])('確認が %i ならログインせず、理由を表示する', async (status, message) => {
    stubMe(status)
    const router = renderAt('/')

    await login()

    expect(await screen.findByRole('alert')).toHaveTextContent(message)
    expect(router.state.location.pathname).toBe('/login')
    expect(sessionStorage.length).toBe(0)
  })
})
