import { createHttpClient } from '@/api'
import type { AuthSession } from '@/auth'

/** ログインしてよいかを確認する。許可されなければ ApiError を投げる。 */
export type VerifySession = (session: AuthSession) => Promise<void>

/** 許可リストは backend だけが持つ。保存前のトークンを使うため、専用のクライアントを作る。 */
export function createSessionVerifier(baseUrl: string): VerifySession {
  return async (session) => {
    await createHttpClient({ baseUrl, getToken: () => session.idToken }).get('/api/v1/me')
  }
}
