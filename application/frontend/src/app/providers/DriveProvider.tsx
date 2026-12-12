import { useMemo } from 'react'
import type { ReactNode } from 'react'
import type { AppConfig } from '@/config'
import {
  createGoogleDriveClient,
  createMockDriveClient,
  DriveClientContext,
} from '@/features/screen-capture'
import { useAuth } from './AuthProvider'

/** ログイン中のアカウントに合わせて、Drive への保存手段を組み立てる。 */
export function DriveProvider({ config, children }: { config: AppConfig; children: ReactNode }) {
  const email = useAuth().session?.email ?? ''
  const { authMode, googleClientId, googleApiKey } = config
  const client = useMemo(() => {
    if (email === '') return null
    if (authMode === 'mock') return createMockDriveClient(email)
    // API キーがない環境では、Drive への保存を表示しない。
    if (googleApiKey === '') return null
    return createGoogleDriveClient({ clientId: googleClientId, apiKey: googleApiKey, email })
  }, [email, authMode, googleClientId, googleApiKey])
  return <DriveClientContext.Provider value={client}>{children}</DriveClientContext.Provider>
}
