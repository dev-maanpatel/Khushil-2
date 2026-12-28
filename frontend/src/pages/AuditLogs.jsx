import { Search } from 'lucide-react'
import { useState } from 'react'
import { Empty, Loaded, PageHeader, Pager, Table } from '../components/ui'
import { dateTime, label } from '../lib/format'
import { useDebounced, useFetch } from '../lib/hooks'

export default function AuditLogs() {
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const state = useFetch('/audit-logs', { search: useDebounced(search) || undefined, page })
  return (
    <>
      <PageHeader title="Audit logs" text="Sign-ins and every important change. Entries cannot be edited or deleted in the app." />
      <div className="relative mb-4"><Search size={16} className="absolute top-2.5 left-3 text-soft" aria-hidden /><input className="input pl-9" type="search" aria-label="Search audit logs" placeholder="Search by person, action or detail" maxLength={100} value={search} onChange={(e) => { setSearch(e.target.value); setPage(1) }} /></div>
      <Loaded state={state} rows={8}>
        {(d) => (
          <div className="card overflow-hidden">
            {d.items.length === 0 ? <Empty title="No entries found" /> : (
              <Table head={['Time', 'Person', 'Action', 'Details', 'Address']}>
                {d.items.map((e) => (
                  <tr key={e.id}>
                    <td className="td whitespace-nowrap">{dateTime(e.created_at)}</td>
                    <td className="td whitespace-nowrap">{e.user ?? 'Unknown'}</td>
                    <td className="td whitespace-nowrap">{label(e.action.replace('.', ' '))}</td>
                    <td className="td min-w-60 break-words">{[e.entity_type && `${label(e.entity_type)} ${e.entity_id ?? ''}`, e.details].filter(Boolean).join(': ')}</td>
                    <td className="td tabular-nums">{e.ip_address}</td>
                  </tr>
                ))}
              </Table>
            )}
            <Pager page={page} size={25} total={d.total} onChange={setPage} />
          </div>
        )}
      </Loaded>
    </>
  )
}
