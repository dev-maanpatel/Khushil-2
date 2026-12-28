import { Bot, Check, X } from 'lucide-react'
import { Link } from 'react-router-dom'
import { CountBars, TrendChart } from '../components/charts'
import TicketTable from '../components/TicketTable'
import { Button, Card, Empty, Loaded, PageHeader, Stat } from '../components/ui'
import { api } from '../lib/api'
import { useAction, useApp, useFetch } from '../lib/hooks'

const TEXT = {
  employee: 'Your tickets and their progress.',
  engineer: 'Your assigned work and the queue.',
  admin: 'Support activity across the company.',
}

function Approvals({ onChange }) {
  const { data, reload } = useFetch('/recommendations')
  const [run, busy] = useAction()
  const items = data?.filter((r) => r.kind === 'assignment') ?? []
  if (!items.length) return null
  const review = async (id, approve) => {
    if (await run(() => api.post(`/recommendations/${id}/review`, { approve }), approve ? 'Engineer assigned.' : 'Suggestion rejected.')) { reload(); onChange() }
  }
  return (
    <Card title={`Assignments waiting for approval (${items.length})`}>
      <ul className="divide-y divide-line">
        {items.slice(0, 5).map((r) => (
          <li key={r.id} className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
            <div className="min-w-0 flex-1 basis-72">
              <Link to={`/tickets/${r.ticket_id}`} className="font-medium text-accent hover:underline">RIQ-{String(r.ticket_id).padStart(5, '0')}</Link>
              <p className="text-soft">{r.content}</p>
            </div>
            <div className="flex gap-2">
              <Button variant="ghost" icon={X} disabled={busy} onClick={() => review(r.id, false)}>Reject</Button>
              <Button icon={Check} disabled={busy} onClick={() => review(r.id, true)}>Approve</Button>
            </div>
          </li>
        ))}
      </ul>
    </Card>
  )
}

export default function Dashboard() {
  const { user } = useApp()
  const state = useFetch('/dashboard')
  return (
    <>
      <PageHeader title={`Hello, ${user.full_name.split(' ')[0]}`} text={TEXT[user.role]}>
        <Link to="/assistant" className="btn btn-ghost"><Bot size={16} aria-hidden />Ask the assistant</Link>
      </PageHeader>
      <Loaded state={state}>
        {(d) => (
          <div className="space-y-5">
            <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
              <Stat name="Active tickets" value={d.totals.open + d.totals.in_progress + d.totals.pending} note={`${d.totals.open} open, ${d.totals.pending} pending`} />
              <Stat name="Past the deadline" value={d.totals.overdue} danger={d.totals.overdue > 0} note="Active and overdue" />
              <Stat name="Resolved" value={d.totals.resolved} note={`Out of ${d.totals.total} tickets`} />
              {user.role === 'employee'
                ? <Stat name="Average resolution" value={d.avg_resolution_hours == null ? 'No data' : `${d.avg_resolution_hours} h`} />
                : <Stat name="Unassigned" value={d.unassigned} note={d.avg_resolution_hours == null ? null : `Average resolution ${d.avg_resolution_hours} h`} />}
            </div>
            {user.role === 'admin' && <Approvals onChange={state.reload} />}
            {d.totals.total > 0 && (
              <div className="grid gap-5 lg:grid-cols-3">
                <Card title="Tickets created, last 30 days" className="lg:col-span-2"><TrendChart data={d.daily} /></Card>
                <Card title="By priority"><CountBars data={d.by_priority.toReversed()} /></Card>
              </div>
            )}
            <div className={`grid gap-5 ${d.by_category.length ? 'xl:grid-cols-3' : ''}`}>
              <section className="card overflow-hidden xl:col-span-2">
                <div className="flex items-center justify-between px-5 pt-5 pb-2">
                  <h2 className="font-semibold">Recent tickets</h2>
                  <Link to="/tickets" className="text-accent hover:underline">View all</Link>
                </div>
                {d.recent.length ? <TicketTable tickets={d.recent} compact /> : (
                  <Empty title="No tickets yet" text="When something breaks, create a ticket and follow it here."><Link to="/tickets/new" className="btn btn-primary">Create a ticket</Link></Empty>
                )}
              </section>
              {d.by_category.length > 0 && <Card title="By category"><CountBars data={d.by_category} /></Card>}
            </div>
          </div>
        )}
      </Loaded>
    </>
  )
}
