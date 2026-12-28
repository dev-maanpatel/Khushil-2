import { CheckCircle2, Loader2, XCircle } from 'lucide-react'
import { lazy, Suspense, useCallback, useEffect, useMemo, useState } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { api } from './lib/api'
import { AppContext } from './lib/hooks'
import { Login, Register } from './pages/Auth'

// Each page is downloaded only when it is opened.
const Dashboard = lazy(() => import('./pages/Dashboard'))
const Tickets = lazy(() => import('./pages/Tickets'))
const NewTicket = lazy(() => import('./pages/NewTicket'))
const TicketDetail = lazy(() => import('./pages/TicketDetail'))
const Assistant = lazy(() => import('./pages/Assistant'))
const Knowledge = lazy(() => import('./pages/Knowledge'))
const Sla = lazy(() => import('./pages/Sla'))
const AiAnalytics = lazy(() => import('./pages/AiAnalytics'))
const Reports = lazy(() => import('./pages/Reports'))
const Users = lazy(() => import('./pages/Users'))
const Departments = lazy(() => import('./pages/Departments'))
const AuditLogs = lazy(() => import('./pages/AuditLogs'))
const Account = lazy(() => import('./pages/Account'))

const Spinner = () => (
  <div className="grid min-h-60 place-items-center" role="status" aria-label="Loading"><Loader2 className="animate-spin text-soft" /></div>
)

export default function App() {
  const [user, setUser] = useState(null)
  const [checking, setChecking] = useState(Boolean(localStorage.getItem('token')))
  const [toasts, setToasts] = useState([])
  const [dark, setDark] = useState(document.documentElement.classList.contains('dark'))

  const toast = useCallback((text, kind = 'success') => {
    const id = crypto.randomUUID()
    setToasts((all) => [...all.slice(-2), { id, text, kind }])
    setTimeout(() => setToasts((all) => all.filter((t) => t.id !== id)), kind === 'error' ? 7000 : 4000)
  }, [])

  useEffect(() => {
    if (localStorage.getItem('token')) {
      api.get('/auth/me').then((r) => setUser(r.data)).catch(() => {}).finally(() => setChecking(false))
    }
    const signedOut = () => { setUser(null); toast('Your session ended. Please sign in again.', 'error') }
    window.addEventListener('signed-out', signedOut)
    return () => window.removeEventListener('signed-out', signedOut)
  }, [toast])

  const context = useMemo(() => ({
    user,
    toast,
    dark,
    signIn: ({ access_token, user: signedIn }) => { localStorage.setItem('token', access_token); setUser(signedIn) },
    signOut: () => { localStorage.removeItem('token'); setUser(null) },
    toggleTheme: () => {
      document.documentElement.classList.toggle('dark', !dark)
      localStorage.theme = dark ? 'light' : 'dark'
      setDark(!dark)
    },
  }), [user, toast, dark])

  const isAdmin = user?.role === 'admin'
  const isStaff = user && user.role !== 'employee'

  return (
    <AppContext.Provider value={context}>
      {checking ? <Spinner /> : !user ? (
        <Routes>
          <Route path="/register" element={<Register />} />
          <Route path="*" element={<Login />} />
        </Routes>
      ) : (
        <Layout>
          <Suspense fallback={<Spinner />}>
            <Routes>
              <Route path="/" element={<Dashboard />} />
              <Route path="/tickets" element={<Tickets />} />
              <Route path="/tickets/new" element={<NewTicket />} />
              <Route path="/tickets/:id" element={<TicketDetail />} />
              <Route path="/assistant" element={<Assistant />} />
              <Route path="/knowledge" element={<Knowledge />} />
              <Route path="/account" element={<Account />} />
              {isStaff && <Route path="/sla" element={<Sla />} />}
              {isAdmin && (
                <>
                  <Route path="/ai" element={<AiAnalytics />} />
                  <Route path="/reports" element={<Reports />} />
                  <Route path="/users" element={<Users />} />
                  <Route path="/departments" element={<Departments />} />
                  <Route path="/audit" element={<AuditLogs />} />
                </>
              )}
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </Layout>
      )}
      <div className="fixed right-4 bottom-4 z-50 flex w-80 max-w-[calc(100%-2rem)] flex-col gap-2" role="status" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} className="card flex items-start gap-2.5 p-3.5 shadow-lg">
            {t.kind === 'error' ? <XCircle size={18} className="shrink-0 text-danger" /> : <CheckCircle2 size={18} className="shrink-0 text-success" />}
            {t.text}
          </div>
        ))}
      </div>
    </AppContext.Provider>
  )
}
