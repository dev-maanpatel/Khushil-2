import { Copy, Download } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Button, Card, Empty, Loaded, PageHeader, Table } from '../components/ui'
import { dateTime, label } from '../lib/format'
import { useApp, useFetch } from '../lib/hooks'

const show = (v) => (v === null ? '' : typeof v === 'string' && /^\d{4}-\d\d-\d\dT.*Z$/.test(v) ? dateTime(v) : v)

function toCsv({ columns, rows }) {
  // A leading quote stops Excel from running a cell that looks like a formula.
  const cell = (v) => `"${String(v ?? '').replace(/^(?=[=+\-@])/, typeof v === 'string' ? "'" : '').replaceAll('"', '""')}"`
  return '\ufeff' + [columns, ...rows].map((r) => r.map(cell).join(',')).join('\r\n')
}

export default function Reports() {
  const { toast } = useApp()
  const list = useFetch('/reports')
  const [key, setKey] = useState(null)
  useEffect(() => { if (!key && list.data) setKey(list.data[0].key) }, [list.data, key])
  const report = useFetch(key && `/reports/${key}`)
  const download = () => {
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob([toCsv(report.data)], { type: 'text/csv' }))
    link.download = `${key}.csv`
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 1000)
  }
  return (
    <>
      <PageHeader title="SQL reports" text="Each report runs a real MySQL query. The query is shown below its result." />
      <Loaded state={list}>
        {(reports) => (
          <div className="grid items-start gap-5 lg:grid-cols-[17rem_1fr]">
            <nav className="card p-2" aria-label="Reports">
              {reports.map((r) => (
                <button key={r.key} type="button" aria-current={r.key === key} onClick={() => setKey(r.key)} className={`block w-full rounded-lg px-3 py-2 text-left ${r.key === key ? 'bg-tint font-medium' : 'text-soft hover:bg-tint/60 hover:text-ink'}`}>{r.title}</button>
              ))}
            </nav>
            <div className="min-w-0 space-y-5">
              <Loaded state={report}>
                {(d) => (
                  <>
                    <Card title={d.title} action={<Button variant="ghost" icon={Download} onClick={download}>CSV</Button>}>
                      {d.rows.length === 0 ? <Empty title="No rows" text="No record matches this query right now." /> : (
                        <div className="max-h-[28rem] overflow-y-auto">
                          <Table head={d.columns.map(label)}>
                            {d.rows.map((row, i) => <tr key={i}>{row.map((v, j) => <td key={j} className={`td ${typeof v === 'number' ? 'tabular-nums' : ''}`}>{show(v)}</td>)}</tr>)}
                          </Table>
                        </div>
                      )}
                    </Card>
                    <Card title="SQL query" action={<Button variant="ghost" icon={Copy} onClick={() => navigator.clipboard.writeText(d.sql).then(() => toast('Query copied.'))}>Copy</Button>}>
                      <p className="mb-3 text-soft">Shows: {d.concepts}</p>
                      <pre className="overflow-x-auto rounded-lg bg-navy p-4 font-mono text-xs leading-relaxed text-slate-200">{d.sql}</pre>
                    </Card>
                  </>
                )}
              </Loaded>
            </div>
          </div>
        )}
      </Loaded>
    </>
  )
}
