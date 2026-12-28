import { Link, useNavigate } from 'react-router-dom'
import { shortDate, slaState } from '../lib/format'
import { useApp } from '../lib/hooks'
import { Badge, PriorityBadge, StatusBadge, Table } from './ui'

export default function TicketTable({ tickets, compact }) {
  const navigate = useNavigate()
  const { user } = useApp()
  const staff = user.role !== 'employee'
  return (
    <Table head={['Ticket', 'Status', 'Priority', ...(compact ? [] : ['Category', staff ? 'Employee' : 'Created', 'Engineer']), 'SLA']}>
      {tickets.map((t) => {
        const sla = slaState(t)
        return (
          <tr key={t.id} className="cursor-pointer transition-colors hover:bg-tint/60" onClick={() => navigate(`/tickets/${t.id}`)}>
            <td className="td min-w-56">
              <Link to={`/tickets/${t.id}`} className="font-medium hover:text-accent" onClick={(e) => e.stopPropagation()}>{t.title}</Link>
              <span className="block text-xs text-soft tabular-nums">{t.number}</span>
            </td>
            <td className="td"><StatusBadge value={t.status} /></td>
            <td className="td"><PriorityBadge value={t.priority} /></td>
            {!compact && (
              <>
                <td className="td whitespace-nowrap">{t.category}</td>
                <td className="td whitespace-nowrap">{staff ? t.employee.full_name : shortDate(t.created_at)}</td>
                <td className="td whitespace-nowrap">{t.engineer?.full_name ?? <span className="text-soft">Unassigned</span>}</td>
              </>
            )}
            <td className="td"><Badge tone={sla.tone}>{sla.text}</Badge></td>
          </tr>
        )
      })}
    </Table>
  )
}
