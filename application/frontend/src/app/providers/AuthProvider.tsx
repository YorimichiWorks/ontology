import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { clearSession, isExpired, loadSession, saveSession } from '@/auth'
import type { AuthClient, AuthSession } from '@/auth'
import {
  createIndexedDbResultStore,
  purgeExpiredResults,
  TranscriptionPersistenceContext,
} from '@/features/transcription'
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
  const [cleanupFailed, setCleanupFailed] = useState(false)
  const resultStore = useMemo(
    () =>
      session?.transcriptionScope
        ? createIndexedDbResultStore(session.transcriptionScope, session.expiresAt * 1000)
        : null,
    [session],
  )

  useEffect(() => {
    if (typeof indexedDB === 'undefined') return
    const purge = () => void purgeExpiredResults().catch(() => setCleanupFailed(true))
    purge()
    const timer = setInterval(purge, 60_000)
    return () => clearInterval(timer)
  }, [])

  // 設定変更前に開始した API 呼び出しが 401 になっても、現在の保存先を破棄する。
  const storeRef = useRef(resultStore)
  useEffect(() => {
    storeRef.current = resultStore
  }, [resultStore])
  const discard = useCallback(() => {
    void storeRef.current?.revoke().catch(() => setCleanupFailed(true))
  }, [])

  const setPersistence = useCallback(
    (enabled: boolean) => {
      if (!session || enabled === !!resultStore) return
      const next = { ...session, transcriptionScope: enabled ? crypto.randomUUID() : undefined }
      saveSession(next)
      discard()
      setSession(next)
    },
    [session, resultStore, discard],
  )

  const sessionRef = useRef(session)

  useEffect(() => {
    sessionRef.current = session
  }, [session])

  const signIn = useCallback(
    async (next: AuthSession) => {
      await verifySession(next)
      discard()
      const fresh = { ...next, transcriptionScope: undefined }
      saveSession(fresh)
      setSession(fresh)
    },
    [verifySession, discard],
  )

  const signOut = useCallback(() => {
    discard()
    clearSession()
    authClient.signOut()
    setSession(null)
  }, [authClient, discard])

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
  const persistence = useMemo(
    () => ({ resultStore, setPersistence, cleanupFailed }),
    [resultStore, setPersistence, cleanupFailed],
  )
  return (
    <AuthContext.Provider value={value}>
      <TranscriptionPersistenceContext.Provider value={persistence}>
        {cleanupFailed && !session && (
          <p role="alert">
            文字起こし結果を削除できませんでした。古いタブを閉じ、サイトデータを削除してください。
          </p>
        )}
        {children}
      </TranscriptionPersistenceContext.Provider>
    </AuthContext.Provider>
  )
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext)
  if (value === null) {
    throw new Error('useAuth は AuthProvider の内側で使う')
  }
  return value
}
