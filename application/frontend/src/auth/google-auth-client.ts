import type { AuthClient } from './auth-client'
import { sessionFromIdToken } from './session'

const GSI_SCRIPT_URL = 'https://accounts.google.com/gsi/client'

interface GoogleIdentity {
  accounts: {
    id: {
      initialize(config: {
        client_id: string
        callback: (response: { credential: string }) => void
      }): void
      renderButton(parent: HTMLElement, options: Record<string, string>): void
      disableAutoSelect(): void
    }
  }
}

declare global {
  interface Window {
    google?: GoogleIdentity
  }
}

let scriptPromise: Promise<GoogleIdentity> | null = null

function loadGoogleScript(): Promise<GoogleIdentity> {
  scriptPromise ??= new Promise((resolve, reject) => {
    const script = document.createElement('script')
    script.src = GSI_SCRIPT_URL
    script.async = true
    script.onload = () =>
      window.google ? resolve(window.google) : reject(new Error('Google ログインを読み込めません'))
    script.onerror = () => {
      scriptPromise = null
      reject(new Error('Google ログインを読み込めません'))
    }
    document.head.append(script)
  })
  return scriptPromise
}

/**
 * Google Identity Services で ID トークンを取得する。
 * SPA にクライアントシークレットを置けないため、認可コード交換は使わない。
 */
export function createGoogleAuthClient(clientId: string): AuthClient {
  return {
    mountSignIn(container, onSession) {
      let cancelled = false
      loadGoogleScript()
        .then((google) => {
          if (cancelled) {
            return
          }
          google.accounts.id.initialize({
            client_id: clientId,
            callback: ({ credential }) => onSession(sessionFromIdToken(credential)),
          })
          google.accounts.id.renderButton(container, { theme: 'outline', size: 'large' })
        })
        .catch((error: unknown) => {
          container.textContent = error instanceof Error ? error.message : 'ログインに失敗しました'
        })
      return () => {
        cancelled = true
        container.replaceChildren()
      }
    },
    signOut() {
      window.google?.accounts.id.disableAutoSelect()
    },
  }
}
