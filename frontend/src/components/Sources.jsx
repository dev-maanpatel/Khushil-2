import { FileText } from 'lucide-react'
import { api } from '../lib/api'
import { percent } from '../lib/format'
import { useAction } from '../lib/hooks'

/** Source citations. The file needs the JWT header, so a plain link would not work. */
export default function Sources({ items }) {
  const [run] = useAction()
  if (!items?.length) return null
  const open = (source) => run(async () => {
    const { data, headers } = await api.get(`/documents/${source.document_id}/file`, { responseType: 'blob' })
    const link = document.createElement('a')
    link.href = URL.createObjectURL(data)
    link.download = `${source.title}.${headers['content-type'].includes('pdf') ? 'pdf' : 'docx'}`
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 1000)
  })
  return (
    <ul className="mt-3 flex flex-wrap gap-2" aria-label="Sources">
      {items.map((s) => (
        <li key={s.number}>
          <button type="button" title={s.excerpt} onClick={() => open(s)} className="flex items-center gap-1.5 rounded-md border border-line bg-card px-2 py-1 text-xs hover:border-accent">
            <FileText size={12} className="text-accent" aria-hidden />[{s.number}] {s.title}{s.page ? `, page ${s.page}` : ''}
            <span className="text-soft">{percent(s.score)} match</span>
          </button>
        </li>
      ))}
    </ul>
  )
}
