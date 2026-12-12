import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { clearSession, isExpired, loadSession, saveSession } from '@/auth'
import type { AuthClient, AuthSession } from '@/auth'
import type { VerifySession } from './verify-session'

interface AuthContextValue {
  session: AuthSession | null
  authClient: AuthClient
  /** backend が利用を認めた場合だけログインする。認めなければ例外を投げる。 */
  signIn: (session: AuthSession) => Promise<void>
  signOut: () => void
  /** 現在の有効なトークン。未ログイン・期限切れなら null。 */
  getToken: () => string | null
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({
  authClient,
  verifySession,
  children,
}: {
  authClient: AuthClient
  verifySession: VerifySession
  children: ReactNode
}) {
  const [session, setSession] = useState<AuthSession | null>(() => loadSession())
  const sessionRef = useRef(session)

  useEffect(() => {
    sessionRef.current = session
  }, [session])

  const signIn = useCallback(
    async (next: AuthSession) => {
      await verifySession(next)
      saveSession(next)
      setSession(next)
    },
    [verifySession],
  )

  const signOut = useCallback(() => {
    clearSession()
    authClient.signOut()
    setSession(null)
  }, [authClient])

  const getToken = useCallback(() => {
    const current = sessionRef.current
    return current !== null && !isExpired(current) ? current.idToken : null
  }, [])

  // 期限が切れたら自動でログアウトする。
  useEffect(() => {
    if (session === null) {
      return
    }
    const remainingMs = Math.max(0, session.expiresAt * 1000 - Date.now())
    const timer = setTimeout(signOut, remainingMs)
    return () => clearTimeout(timer)
  }, [session, signOut])

  const value = useMemo(
    () => ({ session, authClient, signIn, signOut, getToken }),
    [session, authClient, signIn, signOut, getToken],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext)
  if (value === null) {
    throw new Error('useAuth は AuthProvider の内側で使う')
  }
  return value
}
