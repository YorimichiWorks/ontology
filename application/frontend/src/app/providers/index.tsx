import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MotionConfig } from 'motion/react'
import { useState } from 'react'
import type { ReactNode } from 'react'
import type { AppConfig } from '@/config'
import type { AuthClient } from '@/auth'
import { TooltipProvider } from '@/shared/ui/tooltip'
import { ApiProvider } from './ApiProvider'
import { AuthProvider } from './AuthProvider'
import { DriveProvider } from './DriveProvider'
import { ThemeProvider } from './ThemeProvider'
import { createSessionVerifier } from './verify-session'

export { useAuth } from './AuthProvider'
export { useTheme } from './ThemeProvider'
export type { ResolvedTheme, Theme } from './ThemeProvider'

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
  const [verifySession] = useState(() => createSessionVerifier(config.apiBaseUrl))
  return (
    <ThemeProvider>
      {/* OS の「視差効果を減らす」設定が有効なら、移動や拡大のアニメーションを止める。 */}
      <MotionConfig reducedMotion="user">
        <TooltipProvider>
          <AuthProvider authClient={authClient} verifySession={verifySession}>
            <ApiProvider baseUrl={config.apiBaseUrl}>
              <QueryClientProvider client={queryClient}>
                <DriveProvider config={config}>{children}</DriveProvider>
              </QueryClientProvider>
            </ApiProvider>
          </AuthProvider>
        </TooltipProvider>
      </MotionConfig>
    </ThemeProvider>
  )
}
