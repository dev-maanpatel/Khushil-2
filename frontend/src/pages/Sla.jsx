import { useState } from 'react'
import TicketTable from '../components/TicketTable'
import { Button, Card, Empty, Field, Loaded, Modal, PageHeader, PriorityBadge, Stat, Table } from '../components/ui'
import { api } from '../lib/api'
import { duration, slaState } from '../lib/format'
import { useAction, useApp, useFetch } from '../lib/hooks'

export default function Sla() {
  const isAdmin = useApp().user.role === 'admin'
  const board = useFetch('/sla/board')
  const policies = useFetch('/sla/policies')
  const [editing, setEditing] = useState(null)
  const [run, busy] = useAction()
  const save = async (e) => {
    e.preventDefault()
    const form = new FormData(e.target)
    const data = { response_minutes: Number(form.get('response')), resolution_minutes: Number(form.get('resolution')) }
    if (await run(() => api.put(`/sla/policies/${editing.id}`, data), 'SLA targets saved.')) { setEditing(null); policies.reload() }
  }
  return (
    <>
      <PageHeader title="SLA monitor" text="ResolveIQ checks deadlines every minute and alerts the admins and the engineer when one is missed." />
      <Loaded state={board}>
        {(tickets) => {
          const count = (tone) => tickets.filter((t) => slaState(t).tone === tone).length
          return (
            <div className="space-y-5">
              <div className="grid grid-cols-3 gap-3">
                <Stat name="Overdue" value={count('red')} danger={count('red') > 0} />
                <Stat name="Due soon" value={count('amber')} note="Under 25% of the time left" />
                <Stat name="On track" value={count('gray')} />
              </div>
              <section className="card overflow-hidden">
                <h2 className="px-5 pt-5 pb-2 font-semibold">Active tickets by deadline</h2>
                {tickets.length ? <TicketTable tickets={tickets} /> : <Empty title="No active tickets" text="Everything is resolved." />}
              </section>
            </div>
          )
        }}
      </Loaded>
      <Card title="SLA targets" className="mt-5">
        <Table head={['Priority', 'First response', 'Resolution', ...(isAdmin ? [''] : [])]}>
          {policies.data?.map((p) => (
            <tr key={p.id}>
              <td className="td"><PriorityBadge value={p.priority} /></td>
              <td className="td">{duration(p.response_minutes)}</td>
              <td className="td">{duration(p.resolution_minutes)}</td>
              {isAdmin && <td className="td text-right"><Button variant="ghost" onClick={() => setEditing(p)}>Edit</Button></td>}
            </tr>
          ))}
        </Table>
      </Card>
      {editing && (
        <Modal title={`Edit ${editing.priority} priority targets`} onClose={() => setEditing(null)}>
          <form className="space-y-4" onSubmit={save}>
            <Field label="First response (minutes)"><input className="input" type="number" name="response" min={5} max={43200} required defaultValue={editing.response_minutes} /></Field>
            <Field label="Resolution (minutes)" hint="Applies to new tickets. Existing deadlines do not change."><input className="input" type="number" name="resolution" min={15} max={43200} required defaultValue={editing.resolution_minutes} /></Field>
            <div className="flex justify-end"><Button type="submit" busy={busy}>Save targets</Button></div>
          </form>
        </Modal>
      )}
    </>
  )
}
