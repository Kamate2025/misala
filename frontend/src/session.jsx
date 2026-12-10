import { createContext, useContext, useEffect, useState } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { api } from './api'

const SessionContext = createContext(null)
export const useSession = () => useContext(SessionContext)
export const dashboardFor = user => user.role === 'admin' ? '/manage' : '/dashboard'

export function SessionProvider({ children }) {
  const [session, setSession] = useState({ loading: true, user: null })
  useEffect(() => {
    const controller = new AbortController()
    api('/auth/me/', { signal: controller.signal })
      .then(({ user }) => { if (!controller.signal.aborted) setSession({ user }) })
      .catch(error => { if (!controller.signal.aborted) setSession({ user: null, error }) })
    return () => controller.abort()
  }, [])
  return <SessionContext.Provider value={{ ...session, setUser: user => setSession({ user }) }}>
    {children}
  </SessionContext.Provider>
}

export function Access({ admin = false }) {
  const { user, loading, error } = useSession()
  const location = useLocation()
  if (loading) return <main className="workspace">Restoring your session…</main>
  if (error) return <main className="workspace" role="alert">Could not restore your session. <button onClick={() => window.location.reload()}>Retry</button></main>
  if (!user) return <Navigate to="/sign-in" replace state={{ from: location }} />
  if (admin && user.role !== 'admin') return <main className="workspace"><h1>Access denied</h1>
    <p>This area requires catalogue administration access.</p><a href="/dashboard">My dashboard</a></main>
  return <Outlet />
}
