import type { AuthClient } from './auth-client'

/** 開発用。ボタンを押すだけでログインしたことにする。トークンは backend に通らない。 */
export function createMockAuthClient(): AuthClient {
  return {
    mountSignIn(container, onSession) {
      const button = document.createElement('button')
      button.type = 'button'
      button.textContent = 'モックでログイン'
      button.addEventListener('click', () => {
        onSession({
          idToken: 'mock-token',
          email: 'dev@example.com',
          name: 'Dev User',
          expiresAt: Date.now() / 1000 + 3600,
        })
      })
      container.append(button)
      return () => button.remove()
    },
    signOut() {},
  }
}
