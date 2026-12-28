import { Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import TicketTable from '../components/TicketTable'
import { Button, Empty, Loaded, PageHeader, Pager, Select } from '../components/ui'
import { CATEGORIES, PRIORITIES, STATUSES } from '../lib/format'
import { useApp, useDebounced, useFetch } from '../lib/hooks'

const SCOPES = {
  employee: [['all', 'All'], ['active', 'Active'], ['breached', 'Missed SLA']],
  engineer: [['all', 'All'], ['mine', 'Assigned to me'], ['unassigned', 'Unassigned'], ['breached', 'Missed SLA']],
  admin: [['all', 'All'], ['active', 'Active'], ['unassigned', 'Unassigned'], ['breached', 'Missed SLA']],
}
const SIZE = 15

export default function Tickets() {
  const { user } = useApp()
  const [params, setParams] = useSearchParams() // filters live in the URL, so Back works
  const get = (key) => params.get(key) ?? ''
  const [text, setText] = useState(get('search'))
  const search = useDebounced(text)
  const page = Number(get('page')) || 1
  const scope = get('scope') || 'all'

  const update = (changes) => setParams((old) => {
    const next = new URLSearchParams(old)
    if (!('page' in changes)) next.delete('page')
    Object.entries(changes).forEach(([k, v]) => (v ? next.set(k, v) : next.delete(k)))
    return next
  }, { replace: true })
  useEffect(() => { if (search !== get('search')) update({ search }) }, [search])

  const filters = { search: get('search') || undefined, status: get('status') || undefined, priority: get('priority') || undefined, category: get('category') || undefined }
  const state = useFetch('/tickets', { ...filters, scope, page, page_size: SIZE })
  const filtered = scope !== 'all' || Object.values(filters).some(Boolean)

  return (
    <>
      <PageHeader title="Tickets" text={user.role === 'engineer' ? 'Your tickets and the unassigned queue.' : null} />
      <div className="mb-3 flex flex-wrap gap-1" role="group" aria-label="Show">
        {SCOPES[user.role].map(([value, name]) => (
          <button key={value} type="button" aria-pressed={scope === value} onClick={() => update({ scope: value === 'all' ? '' : value })} className={`rounded-lg px-3 py-1.5 font-medium transition-colors ${scope === value ? 'bg-brand text-white' : 'text-soft hover:bg-tint hover:text-ink'}`}>{name}</button>
        ))}
      </div>
      <div className="mb-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-[1fr_repeat(3,10rem)]">
        <div className="relative">
          <Search size={16} className="absolute top-2.5 left-3 text-soft" aria-hidden />
          <input className="input pl-9" type="search" placeholder="Search by title, text or RIQ number" aria-label="Search tickets" maxLength={100} value={text} onChange={(e) => setText(e.target.value)} />
        </div>
        <Select aria-label="Status" empty="Any status" options={STATUSES} value={get('status')} onChange={(e) => update({ status: e.target.value })} />
        <Select aria-label="Priority" empty="Any priority" options={PRIORITIES} value={get('priority')} onChange={(e) => update({ priority: e.target.value })} />
        <Select aria-label="Category" empty="Any category" options={CATEGORIES} value={get('category')} onChange={(e) => update({ category: e.target.value })} />
      </div>
      <Loaded state={state} rows={8}>
        {(d) => (
          <div className={`card overflow-hidden transition-opacity ${state.loading ? 'opacity-60' : ''}`}>
            {d.items.length ? <TicketTable tickets={d.items} /> : (
              <Empty title="No tickets found" text={filtered ? 'Try removing a filter or using a different search.' : 'New tickets will appear here.'}>
                {filtered && <Button variant="ghost" onClick={() => { setText(''); setParams({}) }}>Clear filters</Button>}
              </Empty>
            )}
            <Pager page={page} size={SIZE} total={d.total} onChange={(p) => update({ page: String(p) })} />
          </div>
        )}
      </Loaded>
    </>
  )
}
