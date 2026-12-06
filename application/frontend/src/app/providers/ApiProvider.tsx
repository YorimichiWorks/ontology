import { useMemo } from 'react'
import type { ReactNode } from 'react'
import { ApiClientContext, createHttpClient } from '@/api'
import { useAuth } from './AuthProvider'

export function ApiProvider({ baseUrl, children }: { baseUrl: string; children: ReactNode }) {
  const { getToken, signOut } = useAuth()
  const client = useMemo(
    () => createHttpClient({ baseUrl, getToken, onUnauthorized: signOut }),
    [baseUrl, getToken, signOut],
  )
  return <ApiClientContext.Provider value={client}>{children}</ApiClientContext.Provider>
}
