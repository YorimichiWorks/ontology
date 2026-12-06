import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from './providers'

/** 未ログインならログイン画面へ送る。ログイン後に元の画面へ戻す。 */
export function RequireAuth() {
  const { session } = useAuth()
  const location = useLocation()
  if (session === null) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }
  return <Outlet />
}
