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
    <section>
      <h1>ログイン</h1>
      <div ref={container} />
    </section>
  )
}
