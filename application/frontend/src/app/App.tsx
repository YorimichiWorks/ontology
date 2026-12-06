import { useState } from 'react'
import { RouterProvider } from 'react-router-dom'
import type { AuthClient } from '@/auth'
import type { AppConfig } from '@/config'
import { Providers } from './providers'
import { createRouter } from './router'

export function App({ config, authClient }: { config: AppConfig; authClient: AuthClient }) {
  const [router] = useState(createRouter)
  return (
    <Providers config={config} authClient={authClient}>
      <RouterProvider router={router} />
    </Providers>
  )
}
