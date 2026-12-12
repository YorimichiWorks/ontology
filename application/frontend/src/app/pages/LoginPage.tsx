import { motion } from 'motion/react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { ApiError } from '@/api'
import type { AuthSession } from '@/auth'
import { Loading } from '@/shared/ui/Loading'
import { useAuth } from '../providers'

function signInErrorMessage(error: unknown): string {
  const status = error instanceof ApiError ? error.status : undefined
  if (status === 403) {
    return 'このアカウントは利用できません。'
  }
  if (status === 401) {
    return 'ログインに失敗しました。'
  }
  return '確認できませんでした。もう一度お試しください。'
}

export function LoginPage() {
  const { session, authClient, signIn } = useAuth()
  const location = useLocation()
  const container = useRef<HTMLDivElement>(null)
  const checkingRef = useRef(false)
  const [checking, setChecking] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  const handleSession = useCallback(
    async (next: AuthSession) => {
      // 確認中にもう一度ボタンを押されても、重ねて確認しない。
      if (checkingRef.current) {
        return
      }
      checkingRef.current = true
      setChecking(true)
      setErrorMessage(null)
      try {
        await signIn(next)
      } catch (error) {
        authClient.signOut()
        setErrorMessage(signInErrorMessage(error))
      } finally {
        checkingRef.current = false
        setChecking(false)
      }
    },
    [authClient, signIn],
  )

  useEffect(() => {
    if (container.current === null) {
      return
    }
    return authClient.mountSignIn(container.current, (next) => void handleSession(next))
  }, [authClient, handleSession])

  if (session !== null) {
    const from = (location.state as { from?: string } | null)?.from ?? '/'
    return <Navigate to={from} replace />
  }
  return (
    <div className="relative flex min-h-svh items-center justify-center overflow-hidden bg-background px-4">
      <div
        aria-hidden
        className="pointer-events-none absolute top-1/4 left-1/2 size-[36rem] -translate-x-1/2 rounded-full bg-gradient-to-br from-brand-from/25 to-brand-to/20 blur-3xl"
      />
      <motion.section
        initial={{ opacity: 0, y: 16, scale: 0.98 }}
        animate={{ opacity: 1, y: 0, scale: 1 }}
        transition={{ type: 'spring', stiffness: 220, damping: 24 }}
        className="relative w-full max-w-sm space-y-8 rounded-2xl border bg-card/80 p-8 shadow-xl backdrop-blur-xl"
      >
        <div className="space-y-4 text-center">
          <div className="mx-auto flex size-12 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-from to-brand-to text-lg font-bold text-white shadow-lg shadow-brand-from/30">
            O
          </div>
          <div className="space-y-1">
            <h1 className="text-2xl font-semibold tracking-tight">ログイン</h1>
            <p className="text-sm text-muted-foreground">
              ontology を使うには Google アカウントでログインしてください。
            </p>
          </div>
        </div>
        {/* ログインボタンは AuthClient が描画する。モックのボタンにも見た目を合わせる。 */}
        <div
          ref={container}
          className="flex justify-center [&>button]:inline-flex [&>button]:h-10 [&>button]:w-full [&>button]:items-center [&>button]:justify-center [&>button]:rounded-lg [&>button]:bg-primary [&>button]:text-sm [&>button]:font-medium [&>button]:text-primary-foreground [&>button]:shadow-xs [&>button]:transition-colors [&>button:hover]:bg-primary/90"
        />
        {checking && (
          <div className="text-center">
            <Loading label="確認中…" />
          </div>
        )}
        {errorMessage !== null && (
          <p role="alert" className="text-center text-sm text-destructive">
            {errorMessage}
          </p>
        )}
      </motion.section>
    </div>
  )
}
