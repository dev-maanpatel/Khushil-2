import { AlertCircle, AlertTriangle, ArrowDown, ArrowUp, Flame, Inbox, Loader2, Minus, X } from 'lucide-react'
import { useEffect, useRef } from 'react'
import { label } from '../lib/format'

const TONES = {
  gray: 'bg-slate-100 text-slate-700 dark:bg-slate-700/50 dark:text-slate-200',
  blue: 'bg-blue-50 text-blue-700 dark:bg-blue-500/15 dark:text-blue-300',
  indigo: 'bg-indigo-50 text-indigo-700 dark:bg-indigo-500/20 dark:text-indigo-200',
  amber: 'bg-amber-50 text-amber-800 dark:bg-amber-500/15 dark:text-amber-300',
  green: 'bg-emerald-50 text-emerald-800 dark:bg-emerald-500/15 dark:text-emerald-300',
  red: 'bg-red-50 text-red-700 dark:bg-red-500/15 dark:text-red-300',
}

export function Badge({ tone = 'gray', icon: Icon, children }) {
  return (
    <span className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xs font-medium whitespace-nowrap ${TONES[tone]}`}>
      {Icon && <Icon size={12} aria-hidden />}
      {children}
    </span>
  )
}

const STATUS_TONES = { open: 'blue', in_progress: 'indigo', pending: 'amber', resolved: 'green', closed: 'gray' }
export const StatusBadge = ({ value }) => <Badge tone={STATUS_TONES[value]}>{label(value)}</Badge>

const PRIORITY_STYLES = { critical: ['red', Flame], high: ['amber', ArrowUp], medium: ['blue', Minus], low: ['gray', ArrowDown] }
export function PriorityBadge({ value }) {
  const [tone, icon] = PRIORITY_STYLES[value]
  return <Badge tone={tone} icon={icon}>{label(value)}</Badge>
}

export function PageHeader({ title, text, children }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {text && <p className="mt-1 max-w-2xl text-soft">{text}</p>}
      </div>
      {children && <div className="flex flex-wrap gap-2">{children}</div>}
    </header>
  )
}

export function Card({ title, action, children, className = '' }) {
  return (
    <section className={`card p-5 ${className}`}>
      {title && (
        <div className="mb-4 flex items-center justify-between gap-3">
          <h2 className="font-semibold">{title}</h2>
          {action}
        </div>
      )}
      {children}
    </section>
  )
}

export function Field({ label: text, hint, children }) {
  return (
    <label className="block">
      <span className="mb-1.5 block font-medium">{text}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-soft">{hint}</span>}
    </label>
  )
}

export function Select({ options, empty, ...props }) {
  return (
    <select className="input" {...props}>
      {empty !== undefined && <option value="">{empty}</option>}
      {options.map((o) => (typeof o === 'object' ? <option key={o.value} value={o.value}>{o.label}</option> : <option key={o} value={o}>{label(o)}</option>))}
    </select>
  )
}

export function Button({ busy, variant = 'primary', icon: Icon, children, className = '', ...props }) {
  return (
    <button type="button" {...props} className={`btn btn-${variant} ${className}`} disabled={busy || props.disabled}>
      {busy ? <Loader2 size={16} className="animate-spin" aria-hidden /> : Icon && <Icon size={16} aria-hidden />}
      {children}
    </button>
  )
}

export const Empty = ({ title, text, children }) => (
  <div className="flex flex-col items-center px-6 py-12 text-center">
    <Inbox className="mb-3 text-soft" size={28} strokeWidth={1.5} aria-hidden />
    <p className="font-medium">{title}</p>
    {text && <p className="mt-1 max-w-sm text-soft">{text}</p>}
    {children && <div className="mt-4">{children}</div>}
  </div>
)

export const Skeleton = ({ rows = 5 }) => (
  <div className="space-y-3 p-5" role="status" aria-label="Loading">
    {Array.from({ length: rows }, (_, i) => <div key={i} className="h-5 animate-pulse rounded bg-tint" style={{ width: `${95 - i * 9}%` }} />)}
  </div>
)

/** Shows loading, error, or the children once data exists. */
export function Loaded({ state, rows, children }) {
  if (state.error && !state.data) {
    return (
      <div className="card flex flex-col items-center gap-3 p-10 text-center" role="alert">
        <AlertCircle className="text-danger" aria-hidden />
        <p>{state.error}</p>
        <Button variant="ghost" onClick={state.reload}>Try again</Button>
      </div>
    )
  }
  if (!state.data) return <div className="card"><Skeleton rows={rows} /></div>
  return children(state.data)
}

export function Modal({ title, onClose, children }) {
  const ref = useRef(null)
  useEffect(() => { ref.current.showModal() }, []) // native dialog handles focus and Escape
  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onClick={(e) => e.target === ref.current && ref.current.close()}
      className="m-auto w-[calc(100%-2rem)] max-w-lg rounded-xl border border-line bg-card p-0 text-ink backdrop:bg-navy/50"
      aria-label={title}
    >
      <div className="p-5">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-semibold">{title}</h2>
          <button type="button" className="rounded-md p-1 text-soft hover:bg-tint" onClick={() => ref.current.close()} aria-label="Close"><X size={18} /></button>
        </div>
        {children}
      </div>
    </dialog>
  )
}

export function Confirm({ title, text, action, busy, onConfirm, onClose }) {
  return (
    <Modal title={title} onClose={onClose}>
      <p className="flex gap-3 text-soft"><AlertTriangle size={20} className="shrink-0 text-warning" aria-hidden />{text}</p>
      <div className="mt-6 flex justify-end gap-2">
        <Button variant="ghost" onClick={onClose}>Cancel</Button>
        <Button variant="danger" busy={busy} onClick={onConfirm}>{action}</Button>
      </div>
    </Modal>
  )
}

export function Table({ head, children }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full">
        <thead className="border-b border-line"><tr>{head.map((h) => <th key={h} className="th">{h}</th>)}</tr></thead>
        <tbody className="divide-y divide-line">{children}</tbody>
      </table>
    </div>
  )
}

export function Pager({ page, size, total, onChange }) {
  if (total <= size) return null
  return (
    <nav className="flex items-center justify-between border-t border-line px-4 py-3" aria-label="Pages">
      <span className="text-soft">{(page - 1) * size + 1}–{Math.min(page * size, total)} of {total}</span>
      <div className="flex gap-2">
        <Button variant="ghost" disabled={page === 1} onClick={() => onChange(page - 1)}>Previous</Button>
        <Button variant="ghost" disabled={page * size >= total} onClick={() => onChange(page + 1)}>Next</Button>
      </div>
    </nav>
  )
}

export const Stat = ({ name, value, note, danger }) => (
  <div className="card p-4">
    <p className="text-soft">{name}</p>
    <p className={`mt-1 text-2xl font-semibold tabular-nums ${danger ? 'text-red-600 dark:text-red-400' : ''}`}>{value}</p>
    {note && <p className="mt-0.5 text-xs text-soft">{note}</p>}
  </div>
)
