import { createBrowserRouter } from 'react-router-dom'
import { Layout } from './Layout'
import { RequireAuth } from './RequireAuth'
import { HomePage } from './pages/HomePage'
import { LoginPage } from './pages/LoginPage'

// 機能を足すときは、features/<機能> の公開物をここで保護されたルートに登録する。
export const routes = [
  {
    element: <Layout />,
    children: [
      { path: '/login', element: <LoginPage /> },
      {
        element: <RequireAuth />,
        children: [{ path: '/', element: <HomePage /> }],
      },
    ],
  },
]

export const createRouter = () => createBrowserRouter(routes)
