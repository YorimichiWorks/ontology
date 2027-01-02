import { MarkdownConversionPage } from '@/features/markdown-conversion'
import { useState } from 'react'
import { useAuth } from './providers'
import { createBrowserRouter, useBlocker } from 'react-router-dom'
import { InspectionPage } from '@/features/inspection'
import { KnowledgeCreatePage, KnowledgePage } from '@/features/knowledge'
import { ScreenCapturePage } from '@/features/screen-capture'
import { AppShell } from './layout/AppShell'
import { RequireAuth } from './RequireAuth'
import { HomePage } from './pages/HomePage'
import { LoginPage } from './pages/LoginPage'
import { NotFoundPage } from './pages/NotFoundPage'
import { TranscriptionPage } from '@/features/transcription'
import { SettingsPage } from './pages/SettingsPage'

function MarkdownRoute() {
  const { session } = useAuth()
  const [dirty, setDirty] = useState(false)
  useBlocker(() => dirty && !window.confirm('未保存の編集を破棄して移動しますか？'))
  return session ? (
    <MarkdownConversionPage key={session.email} owner={session.email} onDirty={setDirty} />
  ) : null
}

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
          { path: '/knowledge/new/:type', element: <KnowledgeCreatePage /> },
          { path: '/knowledge/:type?/:id?', element: <KnowledgePage /> },
          { path: '/inspection', element: <InspectionPage /> },
          { path: '/capture', element: <ScreenCapturePage /> },
          { path: '/transcription', element: <TranscriptionPage /> },
          { path: '/markdown-conversion', element: <MarkdownRoute /> },
          { path: '/settings', element: <SettingsPage /> },
          { path: '*', element: <NotFoundPage /> },
        ],
      },
    ],
  },
]

export const createRouter = () => createBrowserRouter(routes)
