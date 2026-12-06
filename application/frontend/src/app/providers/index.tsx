import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { useState } from 'react'
import type { ReactNode } from 'react'
import type { AppConfig } from '@/config'
import type { AuthClient } from '@/auth'
import { ApiProvider } from './ApiProvider'
import { AuthProvider } from './AuthProvider'

export { useAuth } from './AuthProvider'

export function Providers({
  config,
  authClient,
  children,
}: {
  config: AppConfig
  authClient: AuthClient
  children: ReactNode
}) {
  const [queryClient] = useState(() => new QueryClient())
  return (
    <AuthProvider authClient={authClient}>
      <ApiProvider baseUrl={config.apiBaseUrl}>
        <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
      </ApiProvider>
    </AuthProvider>
  )
}
