import { createBrowserRouter } from 'react-router-dom'
import { InspectionPage } from '@/features/inspection'
import { KnowledgePage } from '@/features/knowledge'
import { ScreenCapturePage } from '@/features/screen-capture'
import { AppShell } from './layout/AppShell'
import { RequireAuth } from './RequireAuth'
import { GraphPage } from './pages/GraphPage'
import { HomePage } from './pages/HomePage'
import { LoginPage } from './pages/LoginPage'
import { NotFoundPage } from './pages/NotFoundPage'
import { TranscriptionPage } from '@/features/transcription'
import { SettingsPage } from './pages/SettingsPage'

// 機能を足すときは、features/<機能> の公開物を AppShell の子に登録する。
// サイドバーに出すページは layout/nav-items.ts にも追加する。
export const routes = [
  { path: '/login', element: <LoginPage /> },
  {
    element: <RequireAuth />,
    children: [
      {
        element: <AppShell />,
        children: [
          { path: '/', element: <HomePage /> },
          { path: '/knowledge/new/:type', element: <KnowledgePage creating /> },
          { path: '/knowledge/import/:type', element: <KnowledgePage importing /> },
          { path: '/knowledge/:type?/:id?', element: <KnowledgePage /> },
          { path: '/graph', element: <GraphPage /> },
          { path: '/inspection', element: <InspectionPage /> },
          { path: '/capture', element: <ScreenCapturePage /> },
          { path: '/transcription', element: <TranscriptionPage /> },
          { path: '/settings', element: <SettingsPage /> },
          { path: '*', element: <NotFoundPage /> },
        ],
      },
    ],
  },
]

export const createRouter = () => createBrowserRouter(routes)
