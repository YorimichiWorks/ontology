export interface AuthSession {
  /** 保存を有効にしたログインだけに割り当てるランダムな識別子。 */
  transcriptionScope?: string
  /** backend に Bearer で渡す ID トークン(JWT)。検証は backend が行う。 */
  idToken: string
  email: string
  name: string
  /** 有効期限(UNIX 秒) */
  expiresAt: number
}

const STORAGE_KEY = 'ontology.auth.session'

export function isExpired(session: AuthSession, nowSeconds = Date.now() / 1000): boolean {
  return session.expiresAt <= nowSeconds
}

/** 表示用に JWT の payload を読む。署名の検証はしない(信頼しない)。 */
export function sessionFromIdToken(idToken: string): AuthSession {
  const payload = idToken.split('.')[1]
  if (payload === undefined) {
    throw new Error('ID トークンの形式が不正です')
  }
  const base64 = payload.replace(/-/g, '+').replace(/_/g, '/')
  const bytes = Uint8Array.from(atob(base64), (char) => char.charCodeAt(0))
  const claims: unknown = JSON.parse(new TextDecoder().decode(bytes))
  if (typeof claims !== 'object' || claims === null) {
    throw new Error('ID トークンの形式が不正です')
  }
  const { email, name, exp } = claims as Record<string, unknown>
  if (typeof exp !== 'number') {
    throw new Error('ID トークンに exp がありません')
  }
  return {
    idToken,
    email: typeof email === 'string' ? email : '',
    name: typeof name === 'string' ? name : '',
    expiresAt: exp,
  }
}

export function loadSession(storage: Storage = sessionStorage): AuthSession | null {
  const raw = storage.getItem(STORAGE_KEY)
  if (raw === null) {
    return null
  }
  try {
    const session = JSON.parse(raw) as AuthSession
    if (Number.isFinite(session?.expiresAt) && !isExpired(session)) {
      return session
    }
  } catch {
    // 読み取れない保存データも期限切れと同様に破棄する。
  }
  clearSession(storage)
  return null
}

export function saveSession(session: AuthSession, storage: Storage = sessionStorage): void {
  storage.setItem(STORAGE_KEY, JSON.stringify(session))
}

export function clearSession(storage: Storage = sessionStorage): void {
  storage.removeItem(STORAGE_KEY)
  storage.removeItem('ontology.revision')
}
