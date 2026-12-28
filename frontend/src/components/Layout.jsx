import {
  Bell, BookOpen, Bot, Building2, ChartNoAxesCombined, ClipboardList, Database, LayoutDashboard, LogOut, Menu, Moon,
  ScrollText, Sun, Ticket, Timer, UserRound, Users, X,
} from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom'
import { api } from '../lib/api'
import { label, timeAgo } from '../lib/format'
import { useApp, useFetch } from '../lib/hooks'

const ALL = ['employee', 'engineer', 'admin']
const STAFF = ['engineer', 'admin']
const NAV = [
  { group: 'Support', items: [
    ['/', 'Dashboard', LayoutDashboard, ALL],
    ['/tickets', 'Tickets', Ticket, ALL],
    ['/assistant', 'AI assistant', Bot, ALL],
    ['/knowledge', 'Knowledge base', BookOpen, ALL],
    ['/sla', 'SLA monitor', Timer, STAFF],
  ] },
  { group: 'Insights', items: [
    ['/ai', 'AI analytics', ChartNoAxesCombined, ['admin']],
    ['/reports', 'SQL reports', Database, ['admin']],
  ] },
  { group: 'Manage', items: [
    ['/users', 'Users', Users, ['admin']],
    ['/departments', 'Departments', Building2, ['admin']],
    ['/audit', 'Audit logs', ScrollText, ['admin']],
  ] },
]

export const Logo = () => (
  <span className="flex items-center gap-2.5 text-base font-semibold tracking-tight">
    <img src="/favicon.svg" alt="" className="size-7" />ResolveIQ
  </span>
)

function Notifications() {
  const { data, reload } = useFetch('/notifications')
  const [open, setOpen] = useState(false)
  const box = useRef(null)
  const navigate = useNavigate()

  useEffect(() => {
    const timer = setInterval(() => document.visibilityState === 'visible' && reload(), 30000)
    return () => clearInterval(timer)
  }, [reload])
  useEffect(() => {
    if (!open) return
    const close = (e) => { if (e.key === 'Escape' || (e.type === 'mousedown' && !box.current.contains(e.target))) setOpen(false) }
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', close)
    return () => { document.removeEventListener('mousedown', close); document.removeEventListener('keydown', close) }
  }, [open])

  const read = async (id) => {
    await api.post('/notifications/read', null, { params: id ? { notification_id: id } : {} }).catch(() => {})
    reload()
  }
  const unread = data?.unread ?? 0
  return (
    <div className="relative" ref={box}>
      <button type="button" className="relative rounded-lg p-2 text-soft hover:bg-tint hover:text-ink" onClick={() => { setOpen(!open); if (!open) reload() }} aria-expanded={open} aria-label={`Notifications, ${unread} unread`}>
        <Bell size={18} />
        {unread > 0 && <span className="absolute -top-0.5 -right-0.5 grid h-4 min-w-4 place-items-center rounded-full bg-red-600 px-1 text-[10px] font-semibold text-white">{unread > 99 ? '99+' : unread}</span>}
      </button>
      {open && (
        <div className="card fixed inset-x-4 top-14 z-40 overflow-hidden shadow-xl sm:absolute sm:inset-x-auto sm:top-11 sm:right-0 sm:w-96">
          <div className="flex items-center justify-between border-b border-line px-4 py-3">
            <h2 className="font-semibold">Notifications</h2>
            {unread > 0 && <button type="button" className="text-accent hover:underline" onClick={() => read()}>Mark all as read</button>}
          </div>
          <ul className="max-h-96 divide-y divide-line overflow-y-auto">
            {data?.items.length === 0 && <li className="p-8 text-center text-soft">You have no notifications.</li>}
            {data?.items.map((n) => (
              <li key={n.id}>
                <button type="button" className="flex w-full gap-3 px-4 py-3 text-left hover:bg-tint" onClick={() => { read(n.id); setOpen(false); if (n.ticket_id) navigate(`/tickets/${n.ticket_id}`) }}>
                  <span className={`mt-1.5 size-2 shrink-0 rounded-full ${n.is_read ? '' : 'bg-info'}`} />
                  <span className="min-w-0">
                    <span className={`block ${n.is_read ? '' : 'font-medium'}`}>{n.title}{!n.is_read && <span className="sr-only"> (unread)</span>}</span>
                    <span className="block truncate text-soft">{n.message}</span>
                    <span className="text-xs text-soft">{timeAgo(n.created_at)}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

export default function Layout({ children }) {
  const { user, signOut, dark, toggleTheme } = useApp()
  const [open, setOpen] = useState(false)
  const { pathname } = useLocation()
  useEffect(() => { setOpen(false); window.scrollTo(0, 0) }, [pathname])

  return (
    <div className="min-h-dvh lg:pl-60">
      <a href="#main" className="btn btn-primary fixed top-2 left-2 z-50 -translate-y-20 focus:translate-y-0">Skip to content</a>
      {open && <div className="fixed inset-0 z-30 bg-navy/50 lg:hidden" onClick={() => setOpen(false)} />}
      <aside className={`fixed inset-y-0 left-0 z-40 flex w-60 flex-col bg-navy text-slate-300 transition-transform lg:visible lg:translate-x-0 dark:border-r dark:border-line ${open ? '' : 'invisible -translate-x-full'}`}>
        <div className="flex h-14 items-center justify-between px-4 text-white">
          <Logo />
          <button type="button" className="p-1 lg:hidden" onClick={() => setOpen(false)} aria-label="Close menu"><X size={18} /></button>
        </div>
        <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-3" aria-label="Main">
          {NAV.map(({ group, items }) => {
            const visible = items.filter(([, , , roles]) => roles.includes(user.role))
            return visible.length > 0 && (
              <div key={group}>
                <p className="mb-1 px-3 text-xs text-slate-400">{group}</p>
                {visible.map(([to, name, Icon]) => (
                  <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2 transition-colors ${isActive ? 'bg-white/10 font-medium text-white' : 'hover:bg-white/5 hover:text-white'}`}>
                    <Icon size={17} aria-hidden />{name}
                  </NavLink>
                ))}
              </div>
            )
          })}
        </nav>
        <div className="flex items-center gap-2 border-t border-white/10 p-3">
          <Link to="/account" className="flex min-w-0 flex-1 items-center gap-2.5 rounded-lg p-1.5 hover:bg-white/5">
            <span className="grid size-8 shrink-0 place-items-center rounded-full bg-brand text-white"><UserRound size={16} aria-hidden /></span>
            <span className="min-w-0">
              <span className="block truncate font-medium text-white">{user.full_name}</span>
              <span className="block text-xs text-slate-400">{label(user.role)}</span>
            </span>
          </Link>
          <button type="button" className="rounded-lg p-2 hover:bg-white/10 hover:text-white" onClick={signOut} aria-label="Sign out" title="Sign out"><LogOut size={17} /></button>
        </div>
      </aside>

      <header className="sticky top-0 z-20 flex h-14 items-center gap-2 border-b border-line bg-card px-4 sm:px-6">
        <button type="button" className="-ml-1 rounded-lg p-2 lg:hidden" onClick={() => setOpen(true)} aria-label="Open menu"><Menu size={19} /></button>
        <span className="lg:hidden"><Logo /></span>
        <div className="ml-auto flex items-center gap-1">
          <button type="button" className="rounded-lg p-2 text-soft hover:bg-tint hover:text-ink" onClick={toggleTheme} aria-label={dark ? 'Use light theme' : 'Use dark theme'}>{dark ? <Sun size={18} /> : <Moon size={18} />}</button>
          <Notifications />
          <Link to="/tickets/new" className="btn btn-primary ml-2" aria-label="New ticket"><ClipboardList size={16} aria-hidden /><span className="hidden sm:inline">New ticket</span></Link>
        </div>
      </header>
      <main id="main" className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:py-8">{children}</main>
    </div>
  )
}
