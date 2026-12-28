import { Plus } from 'lucide-react'
import { useState } from 'react'
import { Button, Confirm, Empty, Field, Loaded, Modal, PageHeader, Table } from '../components/ui'
import { api } from '../lib/api'
import { useAction, useFetch } from '../lib/hooks'

export default function Departments() {
  const state = useFetch('/departments')
  const [editing, setEditing] = useState(null)
  const [deleting, setDeleting] = useState(null)
  const [run, busy] = useAction()
  const save = async (e) => {
    e.preventDefault()
    const data = Object.fromEntries(new FormData(e.target))
    if (await run(() => (editing.id ? api.put(`/departments/${editing.id}`, data) : api.post('/departments', data)), 'Department saved.')) { setEditing(null); state.reload() }
  }
  const remove = async () => {
    if (await run(() => api.delete(`/departments/${deleting.id}`), 'Department deleted.')) state.reload()
    setDeleting(null)
  }
  return (
    <>
      <PageHeader title="Departments" text="A department can be deleted only when it has no users or tickets."><Button icon={Plus} onClick={() => setEditing({})}>Add department</Button></PageHeader>
      <Loaded state={state}>
        {(items) => (
          <div className="card overflow-hidden">
            {items.length === 0 ? <Empty title="No departments yet" /> : (
              <Table head={['Department', 'Users', 'Tickets', '']}>
                {items.map((d) => (
                  <tr key={d.id}>
                    <td className="td"><span className="font-medium">{d.name}</span><span className="block text-soft">{d.description}</span></td>
                    <td className="td tabular-nums">{d.users}</td>
                    <td className="td tabular-nums">{d.tickets}</td>
                    <td className="td"><div className="flex justify-end gap-2"><Button variant="ghost" onClick={() => setEditing(d)} aria-label={`Edit ${d.name}`}>Edit</Button><Button variant="ghost" disabled={d.users + d.tickets > 0} onClick={() => setDeleting(d)} aria-label={`Delete ${d.name}`}>Delete</Button></div></td>
                  </tr>
                ))}
              </Table>
            )}
          </div>
        )}
      </Loaded>
      {editing && (
        <Modal title={editing.id ? 'Edit department' : 'Add department'} onClose={() => setEditing(null)}>
          <form className="space-y-4" onSubmit={save}>
            <Field label="Name"><input className="input" name="name" required minLength={2} maxLength={100} defaultValue={editing.name} /></Field>
            <Field label="Description"><input className="input" name="description" maxLength={255} defaultValue={editing.description ?? ''} /></Field>
            <div className="flex justify-end"><Button type="submit" busy={busy}>Save department</Button></div>
          </form>
        </Modal>
      )}
      {deleting && <Confirm title="Delete this department?" text={`"${deleting.name}" will be removed.`} action="Delete department" busy={busy} onClose={() => setDeleting(null)} onConfirm={remove} />}
    </>
  )
}
