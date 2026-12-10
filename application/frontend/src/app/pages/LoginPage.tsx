import { motion } from 'motion/react'
import { useEffect, useRef } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../providers'

export function LoginPage() {
  const { session, authClient, signIn } = useAuth()
  const location = useLocation()
  const container = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (container.current === null) {
      return
    }
    return authClient.mountSignIn(container.current, signIn)
  }, [authClient, signIn])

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
      </motion.section>
    </div>
  )
}
