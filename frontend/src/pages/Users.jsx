import { Plus, Search } from 'lucide-react'
import { useState } from 'react'
import { Badge, Button, Empty, Field, Loaded, Modal, PageHeader, Select, Table } from '../components/ui'
import { api } from '../lib/api'
import { CATEGORIES, label } from '../lib/format'
import { useAction, useApp, useDebounced, useFetch } from '../lib/hooks'

const ROLES = ['employee', 'engineer', 'admin']

function UserForm({ user, departments, onClose, onSaved }) {
  const isSelf = useApp().user.id === user?.id
  const [role, setRole] = useState(user?.role ?? 'employee')
  const [run, busy] = useAction()
  const submit = async (e) => {
    e.preventDefault()
    const form = new FormData(e.target)
    const data = { full_name: form.get('full_name'), department_id: Number(form.get('department_id')) || null, skills: role === 'engineer' ? form.getAll('skills') : [], role }
    if (user) data.is_active = isSelf || form.has('is_active')
    else Object.assign(data, { email: form.get('email'), password: form.get('password') })
    if (await run(() => (user ? api.patch(`/users/${user.id}`, data) : api.post('/users', data)), user ? 'User updated.' : 'User created.')) onSaved()
  }
  return (
    <Modal title={user ? 'Edit user' : 'Add user'} onClose={onClose}>
      <form className="space-y-4" onSubmit={submit}>
        <Field label="Full name"><input className="input" name="full_name" required minLength={2} maxLength={120} defaultValue={user?.full_name} /></Field>
        {!user && <Field label="Email"><input className="input" type="email" name="email" required /></Field>}
        {!user && <Field label="Temporary password" hint="At least 8 characters. Ask the user to change it."><input className="input" type="password" name="password" autoComplete="new-password" required minLength={8} /></Field>}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Role"><Select value={role} disabled={isSelf} onChange={(e) => setRole(e.target.value)} options={ROLES} /></Field>
          <Field label="Department"><Select name="department_id" empty="None" defaultValue={user?.department?.id ?? ''} options={departments.map((d) => ({ value: d.id, label: d.name }))} /></Field>
        </div>
        {role === 'engineer' && (
          <fieldset>
            <legend className="mb-2 font-medium">Skills used for smart assignment</legend>
            <div className="grid grid-cols-2 gap-2">{CATEGORIES.map((c) => <label key={c} className="flex items-center gap-2"><input type="checkbox" className="size-4 accent-brand" name="skills" value={c} defaultChecked={user?.skills.includes(c)} />{c}</label>)}</div>
          </fieldset>
        )}
        {user && !isSelf && <label className="flex items-center gap-2"><input type="checkbox" className="size-4 accent-brand" name="is_active" defaultChecked={user.is_active} />Account is active</label>}
        <div className="flex justify-end"><Button type="submit" busy={busy}>{user ? 'Save changes' : 'Add user'}</Button></div>
      </form>
    </Modal>
  )
}

export default function Users() {
  const [search, setSearch] = useState('')
  const [role, setRole] = useState('')
  const [editing, setEditing] = useState(null)
  const state = useFetch('/users', { search: useDebounced(search) || undefined, role: role || undefined })
  const departments = useFetch('/departments').data ?? []
  return (
    <>
      <PageHeader title="Users" text="Roles decide what each person can see and do."><Button icon={Plus} onClick={() => setEditing('new')}>Add user</Button></PageHeader>
      <div className="mb-4 grid gap-2 sm:grid-cols-[1fr_12rem]">
        <div className="relative"><Search size={16} className="absolute top-2.5 left-3 text-soft" aria-hidden /><input className="input pl-9" type="search" aria-label="Search users" placeholder="Search by name or email" maxLength={100} value={search} onChange={(e) => setSearch(e.target.value)} /></div>
        <Select aria-label="Role" empty="Any role" options={ROLES} value={role} onChange={(e) => setRole(e.target.value)} />
      </div>
      <Loaded state={state}>
        {(users) => (
          <div className="card overflow-hidden">
            {users.length === 0 ? <Empty title="No users found" text="Try a different name or role." /> : (
              <Table head={['Name', 'Role', 'Department', 'Skills', 'Status', '']}>
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="td"><span className="font-medium">{u.full_name}</span><span className="block text-xs text-soft">{u.email}</span></td>
                    <td className="td">{label(u.role)}</td>
                    <td className="td whitespace-nowrap">{u.department?.name ?? 'None'}</td>
                    <td className="td">{u.skills.join(', ')}</td>
                    <td className="td"><Badge tone={u.is_active ? 'green' : 'gray'}>{u.is_active ? 'Active' : 'Inactive'}</Badge></td>
                    <td className="td text-right"><Button variant="ghost" onClick={() => setEditing(u)} aria-label={`Edit ${u.full_name}`}>Edit</Button></td>
                  </tr>
                ))}
              </Table>
            )}
          </div>
        )}
      </Loaded>
      {editing && <UserForm user={editing === 'new' ? null : editing} departments={departments} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); state.reload() }} />}
    </>
  )
}
