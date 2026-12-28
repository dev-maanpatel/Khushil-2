import { Button, Card, Field, PageHeader } from '../components/ui'
import { api } from '../lib/api'
import { label } from '../lib/format'
import { useAction, useApp } from '../lib/hooks'

export default function Account() {
  const { user } = useApp()
  const [run, busy] = useAction()
  const submit = async (e) => {
    e.preventDefault()
    const form = e.target
    if (await run(() => api.put('/auth/password', Object.fromEntries(new FormData(form))), 'Password changed.')) form.reset()
  }
  return (
    <>
      <PageHeader title="Your account" />
      <div className="grid items-start gap-5 md:grid-cols-2">
        <Card title="Profile">
          <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-3">
            {[['Name', user.full_name], ['Email', user.email], ['Role', label(user.role)], ['Department', user.department?.name ?? 'None']].map(([k, v]) => <div key={k} className="contents"><dt className="text-soft">{k}</dt><dd className="break-all">{v}</dd></div>)}
          </dl>
        </Card>
        <Card title="Change password">
          <form className="space-y-4" onSubmit={submit}>
            <Field label="Current password"><input className="input" type="password" name="current_password" autoComplete="current-password" required /></Field>
            <Field label="New password" hint="At least 8 characters"><input className="input" type="password" name="new_password" autoComplete="new-password" required minLength={8} maxLength={128} /></Field>
            <Button type="submit" busy={busy}>Change password</Button>
          </form>
        </Card>
      </div>
    </>
  )
}
