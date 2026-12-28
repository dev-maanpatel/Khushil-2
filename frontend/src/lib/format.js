export const CATEGORIES = ['Hardware', 'Software', 'Network', 'Account Access', 'Email', 'Security', 'Printer']
export const PRIORITIES = ['critical', 'high', 'medium', 'low']
export const STATUSES = ['open', 'in_progress', 'pending', 'resolved', 'closed']
export const ACTIVE = ['open', 'in_progress', 'pending']

export const label = (value) => {
  const text = String(value ?? '').replaceAll('_', ' ')
  return text.charAt(0).toUpperCase() + text.slice(1)
}

export const percent = (value) => (value == null ? 'No data' : `${Math.round(value * 100)}%`)

export const dateTime = (value) =>
  new Date(value).toLocaleString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit' })

export const shortDate = (value) => new Date(value).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })

export function duration(minutes) {
  if (minutes < 60) return `${Math.max(1, Math.round(minutes))} min`
  if (minutes < 2880) return `${Math.round(minutes / 60)} h`
  return `${Math.round(minutes / 1440)} days`
}

export function timeAgo(value) {
  const minutes = (Date.now() - new Date(value)) / 60000
  return minutes < 1 ? 'Just now' : `${duration(minutes)} ago`
}

/** SLA state of a ticket: the text to show and its colour. */
export function slaState(ticket) {
  if (!ACTIVE.includes(ticket.status)) {
    return ticket.sla_breached ? { text: 'Missed SLA', tone: 'red' } : { text: 'Met SLA', tone: 'green' }
  }
  const left = (new Date(ticket.due_at) - Date.now()) / 60000
  if (left < 0) return { text: `${duration(-left)} overdue`, tone: 'red' }
  const total = (new Date(ticket.due_at) - new Date(ticket.created_at)) / 60000
  return { text: `${duration(left)} left`, tone: left < total * 0.25 ? 'amber' : 'gray' }
}
