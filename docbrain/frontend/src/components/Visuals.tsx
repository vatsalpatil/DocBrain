import { ArrowDownRight, ArrowUpRight } from 'lucide-react'
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

const COLORS = ['#7c6cf6', '#22d3ee', '#f472b6', '#facc15', '#4ade80', '#fb923c', '#60a5fa', '#c084fc']

type Kpi = { label: string; value: string | number; delta?: string | number; note?: string }
export type ChartSpec = {
  type: 'bar' | 'line' | 'area' | 'pie' | 'donut'
  title?: string
  xKey?: string
  yKeys?: string[]
  stats?: boolean       // false hides the summary strip (the model sets it when totals or averages would be meaningless)
  data: Record<string, string | number>[]
}

export function parseJson<T>(src: string): T | null {
  try { return JSON.parse(src) as T } catch { return null }
}

export function KpiGrid({ items }: { items: Kpi[] }) {
  return (
    <div className="grid gap-3 [grid-template-columns:repeat(auto-fit,minmax(9rem,1fr))]">
      {items.slice(0, 8).map((k, i) => {
        const d = k.delta == null ? null : String(k.delta)
        const down = d?.trim().startsWith('-')
        return (
          <div key={i} className="rounded-xl border border-border bg-muted/60 p-3">
            <p className="text-xs text-muted-foreground">{k.label}</p>
            <p className="mt-1 text-2xl font-semibold leading-none">{String(k.value)}</p>
            {d && (
              <p className={`mt-1.5 flex items-center gap-0.5 text-xs ${down ? 'text-red-400' : 'text-green-400'}`}>
                {down ? <ArrowDownRight className="size-3.5" /> : <ArrowUpRight className="size-3.5" />}{d.replace(/^[-+]/, '')}
              </p>
            )}
            {k.note && <p className="mt-1 text-xs text-muted-foreground">{k.note}</p>}
          </div>
        )
      })}
    </div>
  )
}

const axis = { stroke: '#8e8eab', fontSize: 12 }
const tip = { contentStyle: { background: '#12121f', border: '1px solid #27273f', borderRadius: 8, fontSize: 12 }, itemStyle: { color: '#e8e8f2' }, labelStyle: { color: '#8e8eab' } }

const fmt = (n: number) => Math.abs(n) >= 1000 ? n.toLocaleString('en-IN', { maximumFractionDigits: 1 }) : String(Math.round(n * 100) / 100)
const pct = (n: number) => `${n > 0 ? '+' : ''}${(Math.round(n * 10) / 10).toLocaleString('en-IN')}%`

/** Numbers worked out here from the chart's own data, so they are always exact: total, average, highest, lowest, and the change from the first to the last point. */
function Stats({ data, xKey, yKey, ordered, share }: { data: Record<string, string | number>[]; xKey: string; yKey: string; ordered: boolean; share: boolean }) {
  const rows = data.filter((r) => typeof r[yKey] === 'number')
  if (rows.length < 3) return null
  const vals = rows.map((r) => r[yKey] as number)
  const total = vals.reduce((a, b) => a + b, 0)
  const hi = rows.reduce((a, b) => ((b[yKey] as number) > (a[yKey] as number) ? b : a))
  const lo = rows.reduce((a, b) => ((b[yKey] as number) < (a[yKey] as number) ? b : a))
  const first = vals[0], last = vals[vals.length - 1]
  const items: [string, string, string?][] = [
    ['Highest', fmt(hi[yKey] as number), `${hi[xKey]}${share && total ? ` · ${(((hi[yKey] as number) / total) * 100).toFixed(1)}% of total` : ''}`],
    ['Lowest', fmt(lo[yKey] as number), String(lo[xKey])],
    ['Average', fmt(total / vals.length)],
  ]
  if (!ordered || share) items.unshift(['Total', fmt(total)])
  if (ordered && first > 0) items.push(['Change', pct(((last - first) / first) * 100), `${rows[0][xKey]} to ${rows[rows.length - 1][xKey]}`])
  return (
    <dl className="mt-3 grid gap-2 [grid-template-columns:repeat(auto-fit,minmax(7.5rem,1fr))]">
      {items.map(([k, v, note]) => (
        <div key={k} className="rounded-lg bg-muted/50 px-2.5 py-1.5">
          <dt className="text-[11px] text-muted-foreground">{k}</dt>
          <dd className={`text-sm font-semibold ${k === 'Change' ? (v.startsWith('-') ? 'text-red-400' : 'text-green-400') : ''}`}>{v}</dd>
          {note && <dd className="truncate text-[11px] text-muted-foreground">{note}</dd>}
        </div>
      ))}
    </dl>
  )
}

export function ChartBlock({ spec }: { spec: ChartSpec }) {
  const data = spec.data.slice(0, 200)
  const xKey = spec.xKey ?? Object.keys(data[0] ?? {})[0] ?? 'name'
  const yKeys = spec.yKeys?.length ? spec.yKeys : Object.keys(data[0] ?? {}).filter((k) => k !== xKey && typeof data[0][k] === 'number')
  const pie = spec.type === 'pie' || spec.type === 'donut'
  const total0 = data.reduce((a, r) => a + (typeof r[yKeys[0]] === 'number' ? (r[yKeys[0]] as number) : 0), 0)
  // the tooltip adds what a reader wants next: the share of the total, and the change from the previous point
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const tooltip = ({ active, payload, label }: any) => {
    if (!active || !payload?.length) return null
    const idx = data.findIndex((r) => r === payload[0].payload)
    return (
      <div style={tip.contentStyle} className="px-2.5 py-1.5">
        <p style={tip.labelStyle}>{pie ? payload[0].name : label}</p>
        {payload.map((p: { name?: string; value?: number; dataKey?: string; color?: string }) => {
          const v = Number(p.value)
          const prev = idx > 0 ? Number(data[idx - 1][p.dataKey as string]) : NaN
          return (
            <p key={p.dataKey} style={{ color: p.color || '#e8e8f2' }}>
              {pie ? '' : `${p.name}: `}{fmt(v)}
              {(pie || yKeys.length === 1) && total0 > 0 && <span style={tip.labelStyle}> · {((v / total0) * 100).toFixed(1)}% of total</span>}
              {!pie && prev > 0 && <span style={tip.labelStyle}> · {pct(((v - prev) / prev) * 100)} vs previous</span>}
            </p>
          )
        })}
      </div>
    )
  }
  const ordered = spec.type === 'line' || spec.type === 'area' || /^(19|20)\d\d|^(fy|q[1-4]|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)/i.test(String(data[0]?.[xKey] ?? ''))
  return (
    <figure className="rounded-xl border border-border bg-black/30 p-3">
      {spec.title && <figcaption className="mb-2 text-sm font-medium">{spec.title}</figcaption>}
      <div className="h-64 w-full">
        <ResponsiveContainer width="100%" height="100%">
          {pie ? (
            <PieChart>
              <Pie data={data} dataKey={yKeys[0]} nameKey={xKey} innerRadius={spec.type === 'donut' ? 50 : 0} outerRadius={90} paddingAngle={2} label={({ percent }: { percent?: number }) => `${((percent ?? 0) * 100).toFixed(0)}%`}>
                {data.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
              </Pie>
              <Tooltip content={tooltip} /><Legend />
            </PieChart>
          ) : spec.type === 'line' ? (
            <LineChart data={data}><CartesianGrid stroke="#27273f" strokeDasharray="3 3" /><XAxis dataKey={xKey} {...axis} /><YAxis {...axis} /><Tooltip content={tooltip} />{yKeys.length > 1 && <Legend />}
              {yKeys.map((k, i) => <Line key={k} dataKey={k} stroke={COLORS[i % COLORS.length]} strokeWidth={2} dot={{ r: 3 }} />)}</LineChart>
          ) : spec.type === 'area' ? (
            <AreaChart data={data}><CartesianGrid stroke="#27273f" strokeDasharray="3 3" /><XAxis dataKey={xKey} {...axis} /><YAxis {...axis} /><Tooltip content={tooltip} />{yKeys.length > 1 && <Legend />}
              {yKeys.map((k, i) => <Area key={k} dataKey={k} stroke={COLORS[i % COLORS.length]} fill={COLORS[i % COLORS.length]} fillOpacity={0.25} />)}</AreaChart>
          ) : (
            <BarChart data={data}><CartesianGrid stroke="#27273f" strokeDasharray="3 3" /><XAxis dataKey={xKey} {...axis} /><YAxis {...axis} /><Tooltip content={tooltip} cursor={{ fill: 'rgb(255 255 255 / 0.05)' }} />{yKeys.length > 1 && <Legend />}
              {yKeys.map((k, i) => <Bar key={k} dataKey={k} fill={COLORS[i % COLORS.length]} radius={[4, 4, 0, 0]} />)}</BarChart>
          )}
        </ResponsiveContainer>
      </div>
      {spec.stats !== false && yKeys[0] && <Stats data={data} xKey={xKey} yKey={yKeys[0]} ordered={ordered} share={pie} />}
    </figure>
  )
}
