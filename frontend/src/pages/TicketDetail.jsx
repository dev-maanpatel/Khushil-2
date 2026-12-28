import { ArrowLeft, Check, Lock, Sparkles, Trash2, UserPlus, X } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import Sources from '../components/Sources'
import { Badge, Button, Card, Confirm, Field, Loaded, Modal, PriorityBadge, Select, StatusBadge } from '../components/ui'
import { api } from '../lib/api'
import { ACTIVE, CATEGORIES, PRIORITIES, dateTime, label, percent, slaState, timeAgo } from '../lib/format'
import { useAction, useApp, useFetch } from '../lib/hooks'

const EVENT_TEXT = {
  created: () => 'created the ticket',
  assigned: (e) => `assigned it to ${e.new_value}`,
  status_changed: (e) => `changed the status from ${label(e.old_value)} to ${label(e.new_value)}`,
  category_changed: (e) => `changed the category from ${e.old_value} to ${e.new_value}`,
  priority_changed: (e) => `changed the priority from ${label(e.old_value)} to ${label(e.new_value)}`,
  sla_breached: () => 'marked the SLA as breached and alerted the admins',
}

function Row({ name, children }) {
  return <div className="flex items-center justify-between gap-3 py-2"><dt className="text-soft">{name}</dt><dd className="text-right">{children}</dd></div>
}

function Recommendation({ item, canReview, busy, review }) {
  const [text, setText] = useState(item.content)
  const solution = item.kind === 'solution'
  const pending = item.status === 'pending'
  return (
    <li className="rounded-lg border border-line p-4">
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <span className="font-medium">{solution ? 'Suggested solution' : 'Suggested engineer'}</span>
        <Badge tone={{ pending: 'amber', approved: 'green', rejected: 'gray' }[item.status]}>{label(item.status)}</Badge>
        {solution && <Badge>{item.mode === 'openai' ? 'OpenAI' : 'Quoted from documents'}</Badge>}
      </div>
      {solution && pending && canReview
        ? <textarea className="input min-h-48" aria-label="Edit the solution before you approve it" value={text} onChange={(e) => setText(e.target.value)} />
        : <p className="whitespace-pre-line">{item.content}</p>}
      {solution ? <Sources items={item.details} /> : (
        <ul className="mt-3 space-y-1.5">
          {item.details.map((d) => (
            <li key={d.engineer_id} className="flex items-center gap-3">
              <span className="w-32 truncate">{d.name}</span>
              <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-tint"><span className="block h-full rounded-full bg-indigo-500" style={{ width: `${d.score}%` }} /></span>
              <span className="w-14 text-right tabular-nums">{d.score}/100</span>
            </li>
          ))}
        </ul>
      )}
      {pending && canReview && (
        <div className="mt-4 flex flex-wrap gap-2">
          <Button icon={Check} disabled={busy} onClick={() => review(item, true, solution ? text : null)}>{solution ? 'Approve and send' : 'Approve'}</Button>
          <Button variant="ghost" icon={X} disabled={busy} onClick={() => review(item, false)}>Reject</Button>
        </div>
      )}
    </li>
  )
}

function Similar({ id }) {
  const { data } = useFetch(`/tickets/${id}/similar`)
  if (!data?.length) return null
  return (
    <Card title="Similar active tickets">
      <ul className="space-y-3">
        {data.map((t) => <li key={t.id}><Link to={`/tickets/${t.id}`} className="font-medium hover:text-accent">{t.title}</Link><p className="text-xs text-soft">{t.number}, {percent(t.score)} similar</p></li>)}
      </ul>
    </Card>
  )
}

export default function TicketDetail() {
  const { id } = useParams()
  const { user } = useApp()
  const navigate = useNavigate()
  const state = useFetch(`/tickets/${id}`)
  const engineers = useFetch(user.role === 'admin' ? '/users' : null, { role: 'engineer' }).data ?? []
  const [run, busy] = useAction()
  const [dialog, setDialog] = useState(null)
  const [comment, setComment] = useState('')
  const [internal, setInternal] = useState(false)
  const [resolution, setResolution] = useState('')

  const act = async (task, message) => {
    const ok = await run(task, message)
    if (ok) state.reload()
    return ok
  }
  const setStatus = (status, extra) => act(() => api.post(`/tickets/${id}/status`, { status, ...extra }), `Ticket is now ${label(status).toLowerCase()}.`)
  const patch = (data, message) => act(() => api.patch(`/tickets/${id}`, data), message)
  const review = (item, approve, content) => act(() => api.post(`/recommendations/${item.id}/review`, { approve, content }), approve ? 'Recommendation approved.' : 'Recommendation rejected.')

  return (
    <>
      <Link to="/tickets" className="mb-4 inline-flex items-center gap-1.5 text-soft hover:text-ink"><ArrowLeft size={15} aria-hidden />All tickets</Link>
      <Loaded state={state} rows={8}>
        {(t) => {
          const active = ACTIVE.includes(t.status)
          const isAdmin = user.role === 'admin'
          const handler = isAdmin || (user.role === 'engineer' && t.engineer?.id === user.id)
          const owner = t.employee.id === user.id
          const sla = slaState(t)
          return (
            <>
              <header className="mb-6 flex flex-wrap items-start justify-between gap-4">
                <div className="min-w-0 flex-1 basis-80">
                  <p className="text-soft tabular-nums">{t.number}</p>
                  <h1 className="text-2xl font-semibold tracking-tight break-words">{t.title}</h1>
                  <div className="mt-2 flex flex-wrap gap-2"><StatusBadge value={t.status} /><PriorityBadge value={t.priority} /><Badge tone={sla.tone}>{sla.text}</Badge></div>
                </div>
                <div className="flex flex-wrap gap-2">
                  {user.role === 'engineer' && !t.engineer && active && <Button icon={UserPlus} busy={busy} onClick={() => act(() => api.post(`/tickets/${id}/claim`), 'Ticket assigned to you.')}>Claim ticket</Button>}
                  {handler && ['open', 'pending'].includes(t.status) && <Button variant="ghost" busy={busy} onClick={() => setStatus('in_progress')}>Start work</Button>}
                  {handler && ['open', 'in_progress'].includes(t.status) && <Button variant="ghost" busy={busy} onClick={() => setStatus('pending')}>Set to pending</Button>}
                  {handler && active && <Button icon={Check} onClick={() => setDialog('resolve')}>Resolve</Button>}
                  {(owner || handler) && t.status === 'resolved' && <><Button variant="ghost" busy={busy} onClick={() => setStatus('open')}>Reopen</Button><Button busy={busy} onClick={() => setStatus('closed')}>Close ticket</Button></>}
                  {isAdmin && <Button variant="ghost" icon={Trash2} onClick={() => setDialog('delete')} aria-label="Delete ticket" title="Delete ticket" />}
                </div>
              </header>

              <div className="grid items-start gap-5 lg:grid-cols-3">
                <div className="space-y-5 lg:col-span-2">
                  <Card title="Description"><p className="break-words whitespace-pre-line">{t.description}</p></Card>
                  {t.resolution && <Card title={active ? 'Previous resolution' : 'Resolution'}><p className="break-words whitespace-pre-line">{t.resolution}</p></Card>}
                  {handler && (active || t.recommendations.length > 0) && (
                    <Card title="AI recommendations" action={active && <Button variant="ghost" icon={Sparkles} busy={busy} onClick={() => act(() => api.post(`/tickets/${id}/recommend-solution`), 'Solution ready for your review.')}>Suggest a solution</Button>}>
                      {t.recommendations.length ? (
                        <ul className="space-y-3">{t.recommendations.map((r) => <Recommendation key={r.id} item={r} busy={busy} review={review} canReview={active && (isAdmin || r.kind === 'solution')} />)}</ul>
                      ) : <p className="text-soft">Get a solution from the knowledge base. The employee sees it only after you approve it.</p>}
                    </Card>
                  )}
                  <Card title="Conversation">
                    <ul className="space-y-4">
                      {t.comments.length === 0 && <li className="text-soft">No replies yet.</li>}
                      {t.comments.map((c) => (
                        <li key={c.id} className={c.is_internal ? 'rounded-lg bg-amber-50 p-3 dark:bg-amber-500/10' : ''}>
                          <p className="mb-1 flex flex-wrap items-center gap-2"><span className="font-medium">{c.user.full_name}</span><span className="text-xs text-soft">{timeAgo(c.created_at)}</span>{c.is_internal && <Badge tone="amber" icon={Lock}>Internal note</Badge>}</p>
                          <p className="break-words whitespace-pre-line">{c.body}</p>
                        </li>
                      ))}
                    </ul>
                    {t.status !== 'closed' && (owner || handler) && (
                      <form className="mt-5 border-t border-line pt-4" onSubmit={async (e) => { e.preventDefault(); if (await act(() => api.post(`/tickets/${id}/comments`, { body: comment, is_internal: internal }), internal ? 'Note added.' : 'Reply sent.')) setComment('') }}>
                        <textarea className="input min-h-24" required maxLength={5000} aria-label="Your reply" placeholder={internal ? 'Only support staff can see this note' : 'Write a reply'} value={comment} onChange={(e) => setComment(e.target.value)} />
                        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
                          {handler ? <label className="flex items-center gap-2"><input type="checkbox" className="size-4 accent-brand" checked={internal} onChange={(e) => setInternal(e.target.checked)} />Internal note</label> : <span />}
                          <Button type="submit" busy={busy}>{internal ? 'Add note' : 'Send reply'}</Button>
                        </div>
                      </form>
                    )}
                  </Card>
                </div>

                <div className="space-y-5">
                  <Card title="Details">
                    {handler && active && (
                      <div className="mb-3 space-y-3 border-b border-line pb-4">
                        {isAdmin && <Field label="Engineer"><Select value={t.engineer?.id ?? ''} disabled={busy} onChange={(e) => e.target.value && patch({ engineer_id: Number(e.target.value) }, 'Engineer assigned.')} empty="Unassigned" options={engineers.filter((u) => u.is_active).map((u) => ({ value: u.id, label: u.full_name }))} /></Field>}
                        <Field label="Priority"><Select value={t.priority} disabled={busy} onChange={(e) => patch({ priority: e.target.value }, 'Priority and deadline updated.')} options={PRIORITIES} /></Field>
                        <Field label="Category"><Select value={t.category} disabled={busy} onChange={(e) => patch({ category: e.target.value }, 'Category updated.')} options={CATEGORIES} /></Field>
                      </div>
                    )}
                    <dl className="divide-y divide-line">
                      {!(handler && active) && <Row name="Category">{t.category}</Row>}
                      {!(isAdmin && active) && <Row name="Engineer">{t.engineer?.full_name ?? 'Unassigned'}</Row>}
                      <Row name="Employee">{t.employee.full_name}</Row>
                      <Row name="Department">{t.department?.name ?? 'None'}</Row>
                      <Row name="Created">{dateTime(t.created_at)}</Row>
                      <Row name="Deadline">{dateTime(t.due_at)}</Row>
                      {t.resolved_at && <Row name="Resolved">{dateTime(t.resolved_at)}</Row>}
                    </dl>
                  </Card>
                  {t.prediction && (
                    <Card title="AI prediction">
                      <p><span className="font-medium">{t.prediction.predicted_category}</span> <span className="text-soft">with {percent(t.prediction.confidence)} confidence</span></p>
                      <p className="mt-1 text-soft">{t.prediction.priority_reason}</p>
                      <div className="mt-3">
                        {t.prediction.confirmed_category
                          ? <Badge tone={t.prediction.confirmed_category === t.prediction.predicted_category ? 'green' : 'amber'}>{t.prediction.confirmed_category === t.prediction.predicted_category ? 'Confirmed by a person' : `Corrected to ${t.prediction.confirmed_category}`}</Badge>
                          : handler && active && <Button variant="ghost" icon={Check} busy={busy} onClick={() => patch({ category: t.category }, 'Category confirmed.')}>Confirm {t.category}</Button>}
                      </div>
                    </Card>
                  )}
                  {handler && active && <Similar id={id} />}
                  <Card title="Timeline">
                    <ol className="space-y-3 border-l border-line pl-4">
                      {t.events.map((e) => (
                        <li key={e.id} className="relative before:absolute before:top-1.5 before:-left-[1.28rem] before:size-2 before:rounded-full before:bg-soft">
                          <p><span className="font-medium">{e.user?.full_name ?? 'ResolveIQ'}</span> {EVENT_TEXT[e.event_type]?.(e) ?? label(e.event_type).replace('Ai ', 'reviewed AI ')}</p>
                          <p className="text-xs text-soft">{dateTime(e.created_at)}</p>
                        </li>
                      ))}
                    </ol>
                  </Card>
                </div>
              </div>

              {dialog === 'resolve' && (
                <Modal title="Resolve ticket" onClose={() => setDialog(null)}>
                  <form className="space-y-4" onSubmit={async (e) => { e.preventDefault(); if (await setStatus('resolved', { resolution })) setDialog(null) }}>
                    <Field label="How was it fixed?" hint="The employee will see this."><textarea className="input min-h-28" required minLength={5} maxLength={5000} value={resolution} onChange={(e) => setResolution(e.target.value)} /></Field>
                    <div className="flex justify-end"><Button type="submit" busy={busy}>Resolve ticket</Button></div>
                  </form>
                </Modal>
              )}
              {dialog === 'delete' && <Confirm title="Delete this ticket?" text={`${t.number} and its whole history will be deleted. This cannot be undone.`} action="Delete ticket" busy={busy} onClose={() => setDialog(null)} onConfirm={async () => { if (await run(() => api.delete(`/tickets/${id}`), 'Ticket deleted.')) navigate('/tickets') }} />}
            </>
          )
        }}
      </Loaded>
    </>
  )
}
