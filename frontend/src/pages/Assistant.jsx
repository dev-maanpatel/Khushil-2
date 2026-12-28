import { Plus, Send, ThumbsDown, ThumbsUp, Trash2 } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import Sources from '../components/Sources'
import { Badge, Button, PageHeader } from '../components/ui'
import { api } from '../lib/api'
import { useAction, useFetch } from '../lib/hooks'

const EXAMPLES = ['My VPN times out at home', 'How do I reset my password?', 'The printer queue is stuck', 'I clicked a phishing link']

export default function Assistant() {
  const navigate = useNavigate()
  const sessions = useFetch('/chat/sessions')
  const [sessionId, setSessionId] = useState(null)
  const [messages, setMessages] = useState([])
  const [question, setQuestion] = useState('')
  const [run, busy] = useAction()
  const end = useRef(null)
  useEffect(() => { end.current?.scrollIntoView({ block: 'nearest' }) }, [messages, busy])

  const open = async (id) => {
    const data = await run(() => api.get(`/chat/sessions/${id}`))
    if (data) { setSessionId(id); setMessages(data) }
  }
  const start = () => { setSessionId(null); setMessages([]) }
  const ask = async (text) => {
    if (busy || text.trim().length < 3) return
    const before = messages
    setQuestion('')
    setMessages([...before, { id: 'sending', role: 'user', content: text }])
    const data = await run(() => api.post('/chat', { question: text, session_id: sessionId }))
    if (!data) { setMessages(before); setQuestion(text); return }
    setMessages([...before, data.question, data.answer])
    setSessionId(data.session_id)
    sessions.reload()
  }
  const rate = async (message, is_helpful) => {
    if (await run(() => api.put(`/chat/messages/${message.id}/feedback`, { is_helpful }), 'Thanks for your feedback.'))
      setMessages((all) => all.map((m) => (m.id === message.id ? { ...m, is_helpful } : m)))
  }
  const remove = async (id) => {
    if (await run(() => api.delete(`/chat/sessions/${id}`), 'Conversation deleted.')) { if (id === sessionId) start(); sessions.reload() }
  }
  const toTicket = (index) => {
    const text = messages[index - 1]?.content ?? ''
    navigate('/tickets/new', { state: { title: text.slice(0, 200), description: text } })
  }

  return (
    <>
      <PageHeader title="AI assistant" text="Answers come only from the knowledge base and show their sources." />
      <div className="grid gap-5 lg:grid-cols-[15rem_1fr]">
        <aside className="card h-fit p-3">
          <Button variant="ghost" icon={Plus} className="w-full" onClick={start}>New conversation</Button>
          <ul className="mt-2 max-h-40 space-y-0.5 overflow-y-auto lg:max-h-[26rem]">
            {sessions.data?.map((s) => (
              <li key={s.id} className={`group flex items-center rounded-lg ${s.id === sessionId ? 'bg-tint' : 'hover:bg-tint/60'}`}>
                <button type="button" className="min-w-0 flex-1 truncate px-3 py-2 text-left" aria-current={s.id === sessionId} onClick={() => open(s.id)}>{s.title}</button>
                <button type="button" className="p-2 text-soft hover:text-danger" aria-label={`Delete conversation: ${s.title}`} onClick={() => remove(s.id)}><Trash2 size={14} /></button>
              </li>
            ))}
          </ul>
        </aside>
        <section className="card flex h-[70dvh] min-h-96 flex-col">
          <div className="flex-1 space-y-6 overflow-y-auto p-5" aria-live="polite">
            {messages.length === 0 && (
              <div className="mx-auto flex h-full max-w-md flex-col justify-center">
                <h2 className="text-lg font-semibold">What do you need help with?</h2>
                <p className="mb-4 text-soft">Ask in your own words, or start with one of these.</p>
                <ul className="divide-y divide-line border-y border-line">
                  {EXAMPLES.map((e) => <li key={e}><button type="button" className="w-full py-2.5 text-left hover:text-accent" onClick={() => ask(e)}>{e}</button></li>)}
                </ul>
              </div>
            )}
            {messages.map((m, i) => m.role === 'user' ? (
              <p key={m.id} className="ml-auto w-fit max-w-[85%] rounded-xl bg-brand px-4 py-2.5 break-words whitespace-pre-line text-white">{m.content}</p>
            ) : (
              <article key={m.id} className="max-w-2xl">
                <p className="leading-relaxed break-words whitespace-pre-line">{m.content}</p>
                <Sources items={m.sources} />
                <div className="mt-3 flex flex-wrap items-center gap-2 text-soft">
                  {m.mode === 'demo' && <Badge>Demo mode: quoted from documents</Badge>}
                  <button type="button" aria-label="Helpful" aria-pressed={m.is_helpful === true} className={`rounded-md p-1.5 hover:bg-tint ${m.is_helpful === true ? 'text-success' : ''}`} onClick={() => rate(m, true)}><ThumbsUp size={15} /></button>
                  <button type="button" aria-label="Not helpful" aria-pressed={m.is_helpful === false} className={`rounded-md p-1.5 hover:bg-tint ${m.is_helpful === false ? 'text-danger' : ''}`} onClick={() => rate(m, false)}><ThumbsDown size={15} /></button>
                  <button type="button" className="text-accent hover:underline" onClick={() => toTicket(i)}>Create a ticket from this</button>
                </div>
              </article>
            ))}
            {busy && messages.at(-1)?.id === 'sending' && <p className="animate-pulse text-soft">Searching the knowledge base…</p>}
            <div ref={end} />
          </div>
          <form className="flex gap-2 border-t border-line p-3" onSubmit={(e) => { e.preventDefault(); ask(question) }}>
            <input className="input" aria-label="Your question" placeholder="Ask about VPN, email, printers…" maxLength={1000} value={question} onChange={(e) => setQuestion(e.target.value)} />
            <Button type="submit" icon={Send} disabled={busy || question.trim().length < 3}>Ask</Button>
          </form>
        </section>
      </div>
    </>
  )
}
