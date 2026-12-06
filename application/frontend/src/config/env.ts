export type ApiMode = 'mock' | 'real'
export type AuthMode = 'mock' | 'google'

export interface AppConfig {
  apiMode: ApiMode
  apiBaseUrl: string
  authMode: AuthMode
  googleClientId: string
}

export function loadConfig(env: ImportMetaEnv = import.meta.env): AppConfig {
  const apiMode = env.VITE_API_MODE ?? 'mock'
  const authMode = env.VITE_AUTH_MODE ?? 'mock'
  const googleClientId = env.VITE_GOOGLE_CLIENT_ID ?? ''

  if (authMode === 'google' && googleClientId === '') {
    throw new Error('VITE_AUTH_MODE=google には VITE_GOOGLE_CLIENT_ID が必要です')
  }

  return {
    apiMode,
    apiBaseUrl: env.VITE_API_BASE_URL ?? '',
    authMode,
    googleClientId,
  }
}
