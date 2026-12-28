import { BadgeCheck, Database, Search } from 'lucide-react'
import { useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { Logo } from '../components/Layout'
import { Button, Field, Select } from '../components/ui'
import { api, errorText } from '../lib/api'
import { useApp, useFetch } from '../lib/hooks'

const POINTS = [
  [Search, 'Sorts every ticket', 'A trained model predicts the category and rules set the priority.'],
  [Database, 'Answers from your documents', 'The assistant shows the source behind each answer.'],
  [BadgeCheck, 'People stay in control', 'AI suggestions wait for approval before they reach anyone.'],
]
const DEMO = [['Employee', 'employee'], ['Engineer', 'engineer'], ['Admin', 'admin']]

function Shell({ title, text, children }) {
  return (
    <div className="grid min-h-dvh lg:grid-cols-[5fr_6fr]">
      <aside className="hidden flex-col justify-between bg-navy p-10 text-white lg:flex">
        <Logo />
        <div>
          <p className="max-w-md text-3xl leading-tight font-semibold tracking-tight text-balance">IT problems, sorted and solved in one place.</p>
          <ul className="mt-10 max-w-sm space-y-6">
            {POINTS.map(([Icon, head, body]) => (
              <li key={head} className="flex gap-4">
                <Icon size={20} className="mt-0.5 shrink-0 text-indigo-300" aria-hidden />
                <div><p className="font-medium">{head}</p><p className="text-slate-400">{body}</p></div>
              </li>
            ))}
          </ul>
        </div>
        <p className="text-slate-400">React, FastAPI, MySQL and FAISS</p>
      </aside>
      <main className="flex items-center justify-center p-6">
        <div className="w-full max-w-sm">
          <div className="mb-8 lg:hidden"><Logo /></div>
          <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
          <p className="mt-1 mb-6 text-soft">{text}</p>
          {children}
        </div>
      </main>
    </div>
  )
}

function useSubmit(path) {
  const { signIn } = useApp()
  const navigate = useNavigate()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async (values) => {
    setBusy(true)
    setError('')
    try {
      const { data } = await api.post(path, values)
      navigate('/')
      signIn(data)
    } catch (e) {
      setError(errorText(e))
      setBusy(false)
    }
  }
  return { submit, error, busy }
}

const Problem = ({ text }) => text && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-red-700 dark:bg-red-500/15 dark:text-red-300">{text}</p>

export function Login() {
  const { submit, error, busy } = useSubmit('/auth/login')
  const [form, setForm] = useState({ email: '', password: '' })
  const { pathname } = useLocation()
  if (pathname !== '/') return <Navigate to="/" replace />
  const set = (e) => setForm({ ...form, [e.target.name]: e.target.value })
  return (
    <Shell title="Sign in" text="Use your work account to continue.">
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); submit(form) }}>
        <Problem text={error} />
        <Field label="Email"><input className="input" type="email" name="email" autoComplete="email" required value={form.email} onChange={set} /></Field>
        <Field label="Password"><input className="input" type="password" name="password" autoComplete="current-password" required value={form.password} onChange={set} /></Field>
        <Button type="submit" busy={busy} className="w-full">Sign in</Button>
      </form>
      <p className="mt-5 text-soft">New here? <Link to="/register" className="font-medium text-accent hover:underline">Create an account</Link></p>
      {import.meta.env.VITE_HIDE_DEMO !== 'true' && (
        <div className="mt-8 border-t border-line pt-5">
          <p className="mb-3 text-soft">Or fill in a demo account:</p>
          <div className="grid grid-cols-3 gap-2">
            {DEMO.map(([name, id]) => <Button key={id} variant="ghost" onClick={() => setForm({ email: `${id}@resolveiq.example.com`, password: 'Demo@12345' })}>{name}</Button>)}
          </div>
        </div>
      )}
    </Shell>
  )
}

export function Register() {
  const { submit, error, busy } = useSubmit('/auth/register')
  const departments = useFetch('/auth/departments').data ?? []
  const onSubmit = (e) => {
    e.preventDefault()
    const values = Object.fromEntries(new FormData(e.target))
    submit({ ...values, department_id: Number(values.department_id) || null })
  }
  return (
    <Shell title="Create your account" text="New accounts start as employees. An admin can change the role.">
      <form className="space-y-4" onSubmit={onSubmit}>
        <Problem text={error} />
        <Field label="Full name"><input className="input" name="full_name" autoComplete="name" required minLength={2} maxLength={120} /></Field>
        <Field label="Work email"><input className="input" type="email" name="email" autoComplete="email" required /></Field>
        <Field label="Department"><Select name="department_id" empty="Choose a department" required options={departments.map((d) => ({ value: d.id, label: d.name }))} /></Field>
        <Field label="Password" hint="At least 8 characters"><input className="input" type="password" name="password" autoComplete="new-password" required minLength={8} maxLength={128} /></Field>
        <Button type="submit" busy={busy} className="w-full">Create account</Button>
      </form>
      <p className="mt-5 text-soft">Already registered? <Link to="/" className="font-medium text-accent hover:underline">Sign in</Link></p>
    </Shell>
  )
}
