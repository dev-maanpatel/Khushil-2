import { RefreshCw } from 'lucide-react'
import { CountBars } from '../components/charts'
import { Button, Card, Loaded, PageHeader, Stat, Table } from '../components/ui'
import { api } from '../lib/api'
import { label, percent, timeAgo } from '../lib/format'
import { useAction, useFetch } from '../lib/hooks'

function Confusion({ classes, matrix }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-xs">
        <caption className="mb-3 text-left text-sm text-soft">Rows are the true category and columns are the prediction. The diagonal is correct.</caption>
        <thead><tr><th />{classes.map((c) => <th key={c} className="px-1 pb-2 font-medium text-soft">{c}</th>)}</tr></thead>
        <tbody>
          {matrix.map((row, i) => {
            const total = row.reduce((a, b) => a + b, 0)
            return (
              <tr key={classes[i]}>
                <th className="pr-3 text-left font-medium whitespace-nowrap text-soft">{classes[i]}</th>
                {row.map((n, j) => {
                  const share = n / total
                  return <td key={j} title={`${classes[i]} predicted as ${classes[j]}: ${n}`} className="h-9 min-w-12 border-2 border-card text-center tabular-nums" style={{ background: n ? `color-mix(in srgb, #4f46e5 ${10 + share * 90}%, var(--card))` : 'var(--tint)', color: share > 0.45 ? '#fff' : 'var(--ink)' }}>{n}</td>
                })}
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

export default function AiAnalytics() {
  const state = useFetch('/ai/analytics')
  const [run, busy] = useAction()
  const retrain = async () => { if (await run(() => api.post('/ai/retrain'), 'Model retrained.')) state.reload() }
  return (
    <>
      <PageHeader title="AI analytics" text="How the model and the assistant perform.">
        <Button icon={RefreshCw} busy={busy} onClick={retrain}>Retrain model</Button>
      </PageHeader>
      <Loaded state={state} rows={10}>
        {({ model, live, reviews, assistant, gaps }) => (
          <div className="space-y-5">
            <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
              <Stat name="Test accuracy" value={percent(model.comparison[0].accuracy)} note="5-fold cross-validation" />
              <Stat name="Accuracy on tickets" value={percent(live.accuracy)} note={live.confirmed ? `${live.confirmed} checked by staff` : 'Staff have not checked any yet'} />
              <Stat name="Questions answered" value={`${assistant.questions - assistant.unanswered} of ${assistant.questions}`} note={`${assistant.unanswered} had no matching document`} />
              <Stat name="Helpful answers" value={`${assistant.helpful} of ${assistant.rated}`} note="From thumbs up and down" />
            </div>
            <div className="grid gap-5 lg:grid-cols-3">
              <Card title="Where the classifier is right and wrong" className="lg:col-span-2"><Confusion classes={model.classes} matrix={model.confusion_matrix} /></Card>
              <Card title="F1 score by category">
                <CountBars dataKey="score" format={(v) => v.toFixed(2)} data={Object.entries(model.f1_by_category).map(([name, score]) => ({ name, score })).sort((a, b) => b.score - a.score)} />
              </Card>
            </div>
            <div className="grid gap-5 lg:grid-cols-2">
              <Card title="Model comparison">
                <Table head={['Model', 'Accuracy', 'Macro F1']}>
                  {model.comparison.map((m, i) => <tr key={m.model}><td className="td">{m.model}{i === 0 && <span className="text-soft"> (in use)</span>}</td><td className="td tabular-nums">{percent(m.accuracy)}</td><td className="td tabular-nums">{m.macro_f1.toFixed(2)}</td></tr>)}
                </Table>
                <p className="mt-3 text-soft">Trained on {model.training_rows} tickets, including {model.confirmed_ticket_rows} confirmed by staff.</p>
              </Card>
              <Card title="Human reviews of AI suggestions">
                <Table head={['Suggestion', 'Waiting', 'Approved', 'Rejected']}>
                  {['assignment', 'solution'].map((kind) => {
                    const n = (status) => reviews.find((r) => r.kind === kind && r.status === status)?.count ?? 0
                    return <tr key={kind}><td className="td">{label(kind)}</td>{['pending', 'approved', 'rejected'].map((s) => <td key={s} className="td tabular-nums">{n(s)}</td>)}</tr>
                  })}
                </Table>
                <p className="mt-3 text-soft">Assistant: {assistant.mode === 'openai' ? 'OpenAI writes the answers' : 'demo mode, quoting documents'}. Search index: {assistant.vectors} parts{assistant.embedder ? `, ${assistant.embedder.split('/').at(-1)}` : ''}.</p>
              </Card>
            </div>
            <Card title="Knowledge gaps">
              <p className="mb-3 text-soft">Questions the knowledge base could not answer. Upload a guide for the common ones.</p>
              {gaps.length === 0 ? <p>No unanswered questions so far.</p> : (
                <Table head={['Question', 'Times asked', 'Last asked']}>
                  {gaps.map((g) => <tr key={g.question}><td className="td min-w-60">{g.question}</td><td className="td tabular-nums">{g.times}</td><td className="td whitespace-nowrap">{timeAgo(g.last_asked)}</td></tr>)}
                </Table>
              )}
            </Card>
          </div>
        )}
      </Loaded>
    </>
  )
}
