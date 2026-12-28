import { Area, AreaChart, Bar, BarChart, CartesianGrid, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { shortDate } from '../lib/format'

const axis = { stroke: 'var(--line)', tick: { fill: 'var(--soft)', fontSize: 12 }, tickLine: false }

function Tip({ active, payload, label, name = (v) => v }) {
  if (!active || !payload?.length) return null
  return (
    <div className="rounded-lg border border-line bg-card px-3 py-2 shadow-lg">
      <p className="text-xs text-soft">{name(label)}</p>
      <p className="font-semibold tabular-nums">{payload[0].value} tickets</p>
    </div>
  )
}

/** Tickets per day. */
export function TrendChart({ data }) {
  return (
    <figure aria-label={`Tickets per day for 30 days, ${data.reduce((s, d) => s + d.tickets, 0)} in total`}>
      <ResponsiveContainer width="100%" height={230}>
        <AreaChart data={data} margin={{ top: 8, right: 8, left: -24, bottom: 0 }}>
          <CartesianGrid vertical={false} stroke="var(--line)" />
          <XAxis dataKey="date" {...axis} tickFormatter={shortDate} minTickGap={40} />
          <YAxis {...axis} axisLine={false} allowDecimals={false} />
          <Tooltip content={<Tip name={shortDate} />} cursor={{ stroke: 'var(--soft)' }} />
          <Area dataKey="tickets" type="linear" stroke="#6366f1" strokeWidth={2} fill="#6366f1" fillOpacity={0.12} isAnimationActive={false} activeDot={{ r: 5, stroke: 'var(--card)', strokeWidth: 2 }} />
        </AreaChart>
      </ResponsiveContainer>
    </figure>
  )
}

/** Horizontal bars with the value beside each bar. */
export function CountBars({ data, dataKey = 'tickets', format = (v) => v }) {
  return (
    <ResponsiveContainer width="100%" height={data.length * 34 + 8}>
      <BarChart data={data} layout="vertical" margin={{ top: 0, right: 40, left: 0, bottom: 0 }} accessibilityLayer>
        <XAxis type="number" hide />
        <YAxis type="category" dataKey="name" width={112} {...axis} axisLine={false} tickFormatter={(v) => v.charAt(0).toUpperCase() + v.slice(1)} />
        <Bar dataKey={dataKey} fill="#6366f1" radius={[0, 4, 4, 0]} barSize={14} isAnimationActive={false}>
          <LabelList dataKey={dataKey} position="right" fill="var(--ink)" fontSize={12} formatter={format} />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}
