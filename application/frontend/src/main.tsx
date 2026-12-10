import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { App } from '@/app/App'
import { createGoogleAuthClient, createMockAuthClient } from '@/auth'
import { loadConfig } from '@/config'
import './index.css'

async function bootstrap() {
  const config = loadConfig()

  if (config.apiMode === 'mock') {
    const { worker } = await import('@/api/mocks/browser')
    await worker.start({ onUnhandledFrame: 'bypass' })
  }

  const authClient =
    config.authMode === 'google'
      ? createGoogleAuthClient(config.googleClientId)
      : createMockAuthClient()

  createRoot(document.getElementById('root')!).render(
    <StrictMode>
      <App config={config} authClient={authClient} />
    </StrictMode>,
  )
}

void bootstrap()
