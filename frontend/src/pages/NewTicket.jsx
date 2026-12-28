import { Sparkles } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { Button, Card, Field, PageHeader, PriorityBadge, Select, StatusBadge } from '../components/ui'
import { api } from '../lib/api'
import { CATEGORIES, percent } from '../lib/format'
import { useAction, useDebounced } from '../lib/hooks'

export default function NewTicket() {
  const navigate = useNavigate()
  const [form, setForm] = useState({ title: '', description: '', category: '', ...useLocation().state })
  const [analysis, setAnalysis] = useState(null)
  const [run, busy] = useAction()
  const text = useDebounced(JSON.stringify([form.title.trim(), form.description.trim()]), 600)

  // Ask the AI for a preview when the user stops typing.
  useEffect(() => {
    const [title, description] = JSON.parse(text)
    if (title.length < 5 || description.length < 10) return setAnalysis(null)
    let current = true
    api.post('/tickets/analyze', { title, description }).then((r) => current && setAnalysis(r.data)).catch(() => {})
    return () => { current = false }
  }, [text])

  const set = (e) => setForm({ ...form, [e.target.name]: e.target.value })
  const submit = async (e) => {
    e.preventDefault()
    const ticket = await run(() => api.post('/tickets', { ...form, category: form.category || null }), 'Ticket created.')
    if (ticket) navigate(`/tickets/${ticket.id}`)
  }
  return (
    <>
      <PageHeader title="New ticket" text="Describe the problem. The AI suggests a category and priority as you type." />
      <div className="grid items-start gap-5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <form className="space-y-4" onSubmit={submit}>
            <Field label="Title"><input className="input" name="title" required minLength={5} maxLength={200} placeholder="VPN times out at home" value={form.title} onChange={set} /></Field>
            <Field label="Description" hint="Include the error message, when it started and what you already tried."><textarea className="input min-h-44" name="description" required minLength={10} maxLength={5000} value={form.description} onChange={set} /></Field>
            <Field label="Category"><Select name="category" empty={analysis ? `Use AI suggestion (${analysis.category})` : 'Use AI suggestion'} options={CATEGORIES} value={form.category} onChange={set} /></Field>
            <Button type="submit" busy={busy}>Create ticket</Button>
          </form>
        </Card>
        <Card title="AI preview">
          <div aria-live="polite">
            {!analysis ? <p className="flex gap-2 text-soft"><Sparkles size={16} className="mt-0.5 shrink-0" aria-hidden />Add a title and a description to see the prediction.</p> : (
              <div className="space-y-5">
                <div>
                  <p className="text-soft">Category</p>
                  <p className="text-lg font-semibold">{analysis.category}</p>
                  <p className="text-soft">{percent(analysis.confidence)} confidence{analysis.confidence < 0.5 && '. Please check this and choose a category if it is wrong.'}</p>
                </div>
                <div>
                  <p className="mb-1 text-soft">Priority</p>
                  <PriorityBadge value={analysis.priority} />
                  <p className="mt-1.5 text-soft">{analysis.priority_reason}</p>
                </div>
                {analysis.duplicates.length > 0 && (
                  <div>
                    <p className="font-medium">Possible duplicates</p>
                    <p className="mb-2 text-soft">Check these before you create another ticket.</p>
                    <ul className="space-y-2">
                      {analysis.duplicates.map((d) => (
                        <li key={d.id}><Link to={`/tickets/${d.id}`} className="block rounded-lg border border-line p-3 hover:border-accent">
                          <span className="block font-medium">{d.title}</span>
                          <span className="mt-1 flex items-center gap-2 text-xs text-soft">{d.number} <StatusBadge value={d.status} /> {percent(d.score)} similar</span>
                        </Link></li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </div>
        </Card>
      </div>
    </>
  )
}
