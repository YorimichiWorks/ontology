export type ApiMode = 'mock' | 'real'
export type AuthMode = 'mock' | 'google'

export interface AppConfig {
  apiMode: ApiMode
  apiBaseUrl: string
  authMode: AuthMode
  googleClientId: string
  /** フォルダの選択画面(Google Picker)用。空なら Drive への保存を使わない。 */
  googleApiKey: string
}

const API_MODES: readonly ApiMode[] = ['mock', 'real']
const AUTH_MODES: readonly AuthMode[] = ['mock', 'google']

function parseMode<T extends string>(name: string, value: string, allowed: readonly T[]): T {
  const found = allowed.find((mode) => mode === value)
  if (found === undefined) {
    throw new Error(`${name} は ${allowed.join(' / ')} のいずれかにしてください: "${value}"`)
  }
  return found
}

function isHttpUrl(value: string): boolean {
  try {
    const { protocol } = new URL(value)
    return protocol === 'http:' || protocol === 'https:'
  } catch {
    return false
  }
}

/** 環境変数を読み、不正な設定は起動時に例外で知らせる。 */
export function loadConfig(env: Partial<ImportMetaEnv> = import.meta.env): AppConfig {
  const apiMode = parseMode('VITE_API_MODE', env.VITE_API_MODE ?? 'mock', API_MODES)
  const authMode = parseMode('VITE_AUTH_MODE', env.VITE_AUTH_MODE ?? 'mock', AUTH_MODES)
  const apiBaseUrl = env.VITE_API_BASE_URL ?? ''
  const googleClientId = env.VITE_GOOGLE_CLIENT_ID ?? ''
  const googleApiKey = env.VITE_GOOGLE_API_KEY ?? ''

  if (env.PROD === true && (apiMode === 'mock' || authMode === 'mock')) {
    throw new Error('本番ビルドでは VITE_API_MODE と VITE_AUTH_MODE に mock を使えません')
  }
  if (apiMode === 'real' && !isHttpUrl(apiBaseUrl)) {
    throw new Error('VITE_API_MODE=real には http(s) の VITE_API_BASE_URL が必要です')
  }
  if (authMode === 'google' && googleClientId === '') {
    throw new Error('VITE_AUTH_MODE=google には VITE_GOOGLE_CLIENT_ID が必要です')
  }

  return { apiMode, apiBaseUrl, authMode, googleClientId, googleApiKey }
}
