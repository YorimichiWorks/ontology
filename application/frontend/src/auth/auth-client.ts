import type { AuthSession } from './session'

/** ログイン手段。Google とモックを同じ形で扱い、画面は手段を知らない。 */
export interface AuthClient {
  /**
   * container にログインボタンを描画する。
   * ログインに成功したら onSession を呼ぶ。戻り値は後片付けの関数。
   */
  mountSignIn(container: HTMLElement, onSession: (session: AuthSession) => void): () => void
  /** ログアウト時の後片付け(自動サインインの無効化など)。 */
  signOut(): void
}
