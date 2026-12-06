import { Outlet } from 'react-router-dom'
import { useAuth } from './providers'

export function Layout() {
  const { session, signOut } = useAuth()
  return (
    <>
      <header>
        <strong>ontology</strong>
        {session !== null && (
          <>
            <span> {session.email} </span>
            <button type="button" onClick={signOut}>
              ログアウト
            </button>
          </>
        )}
      </header>
      <main>
        <Outlet />
      </main>
    </>
  )
}
