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

describe('ルーティングと認証ガード', () => {
  beforeEach(() => sessionStorage.clear())

  it('未ログインで保護された画面を開くとログイン画面へ送る', () => {
    const router = renderAt('/')

    expect(router.state.location.pathname).toBe('/login')
    expect(screen.getByRole('heading', { name: 'ログイン' })).toBeInTheDocument()
  })

  it('ログインすると元の画面へ戻る', async () => {
    const router = renderAt('/')

    await userEvent.click(screen.getByRole('button', { name: 'モックでログイン' }))

    expect(router.state.location.pathname).toBe('/')
    expect(screen.getByRole('heading', { name: 'ホーム' })).toBeInTheDocument()
  })

  it('ログアウトするとログイン画面へ戻る', async () => {
    const router = renderAt('/')
    await userEvent.click(screen.getByRole('button', { name: 'モックでログイン' }))

    await userEvent.click(screen.getByRole('button', { name: 'ログアウト' }))

    expect(router.state.location.pathname).toBe('/login')
    expect(sessionStorage.length).toBe(0)
  })
})
