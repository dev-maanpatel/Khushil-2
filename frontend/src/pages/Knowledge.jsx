import { Trash2, Upload } from 'lucide-react'
import { useState } from 'react'
import { Button, Confirm, Empty, Field, Loaded, Modal, PageHeader, Select, Table } from '../components/ui'
import { api } from '../lib/api'
import { CATEGORIES, shortDate } from '../lib/format'
import { useAction, useApp, useFetch } from '../lib/hooks'

const size = (bytes) => (bytes < 1048576 ? `${Math.ceil(bytes / 1024)} KB` : `${(bytes / 1048576).toFixed(1)} MB`)

export default function Knowledge() {
  const isAdmin = useApp().user.role === 'admin'
  const state = useFetch('/documents')
  const [dialog, setDialog] = useState(null)
  const [run, busy] = useAction()
  const upload = async (e) => {
    e.preventDefault()
    const form = new FormData(e.target)
    if (!form.get('category')) form.delete('category')
    if (await run(() => api.post('/documents', form), 'Document added. The assistant can use it now.')) { setDialog(null); state.reload() }
  }
  const remove = async () => {
    if (await run(() => api.delete(`/documents/${dialog.id}`), 'Document deleted.')) { setDialog(null); state.reload() }
  }
  return (
    <>
      <PageHeader title="Knowledge base" text="The assistant answers from these documents.">
        {isAdmin && <Button icon={Upload} onClick={() => setDialog('upload')}>Upload document</Button>}
      </PageHeader>
      <Loaded state={state}>
        {(docs) => (
          <div className="card overflow-hidden">
            {docs.length === 0 ? <Empty title="No documents yet" text="Upload a PDF or DOCX guide so the assistant has something to answer from." /> : (
              <Table head={['Document', 'Category', 'Searchable parts', 'Size', 'Added', ...(isAdmin ? [''] : [])]}>
                {docs.map((d) => (
                  <tr key={d.id}>
                    <td className="td min-w-64"><DocumentLink doc={d} /></td>
                    <td className="td whitespace-nowrap">{d.category ?? 'General'}</td>
                    <td className="td tabular-nums">{d.chunk_count}</td>
                    <td className="td whitespace-nowrap">{size(d.file_size)}</td>
                    <td className="td whitespace-nowrap">{shortDate(d.created_at)}</td>
                    {isAdmin && <td className="td text-right"><button type="button" className="rounded-md p-1.5 text-soft hover:bg-tint hover:text-danger" aria-label={`Delete ${d.title}`} onClick={() => setDialog(d)}><Trash2 size={16} /></button></td>}
                  </tr>
                ))}
              </Table>
            )}
          </div>
        )}
      </Loaded>
      {dialog === 'upload' && (
        <Modal title="Upload document" onClose={() => setDialog(null)}>
          <form className="space-y-4" onSubmit={upload}>
            <Field label="Title"><input className="input" name="title" required minLength={3} maxLength={200} /></Field>
            <Field label="Category"><Select name="category" empty="General" options={CATEGORIES} /></Field>
            <Field label="File" hint="PDF or DOCX with selectable text, up to 10 MB"><input className="input" type="file" name="file" accept=".pdf,.docx" required /></Field>
            <div className="flex justify-end"><Button type="submit" busy={busy}>Upload</Button></div>
          </form>
        </Modal>
      )}
      {dialog?.id && <Confirm title="Delete this document?" text={`"${dialog.title}" will be removed from the library, and the assistant will stop using it.`} action="Delete document" busy={busy} onClose={() => setDialog(null)} onConfirm={remove} />}
    </>
  )
}

function DocumentLink({ doc }) {
  const [run] = useAction()
  const open = () => run(async () => {
    const { data } = await api.get(`/documents/${doc.id}/file`, { responseType: 'blob' })
    const link = document.createElement('a')
    link.href = URL.createObjectURL(data)
    link.download = doc.file_name
    link.click()
    setTimeout(() => URL.revokeObjectURL(link.href), 1000)
  })
  return <button type="button" className="text-left font-medium hover:text-accent" onClick={open} title="Download">{doc.title}<span className="block text-xs font-normal text-soft">{doc.file_name}</span></button>
}
