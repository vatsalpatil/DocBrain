import { ArrowDownRight, ArrowUpRight } from 'lucide-react'
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

const COLORS = ['#7c6cf6', '#22d3ee', '#f472b6', '#facc15', '#4ade80', '#fb923c', '#60a5fa', '#c084fc']

type Kpi = { label: string; value: string | number; delta?: string | number; note?: string }
export type ChartSpec = {
  type: 'bar' | 'line' | 'area' | 'pie' | 'donut'
  title?: string
  xKey?: string
  yKeys?: string[]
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

export function ChartBlock({ spec }: { spec: ChartSpec }) {
  const data = spec.data.slice(0, 200)
  const xKey = spec.xKey ?? Object.keys(data[0] ?? {})[0] ?? 'name'
  const yKeys = spec.yKeys?.length ? spec.yKeys : Object.keys(data[0] ?? {}).filter((k) => k !== xKey && typeof data[0][k] === 'number')
  const pie = spec.type === 'pie' || spec.type === 'donut'
  return (
    <figure className="rounded-xl border border-border bg-black/30 p-3">
      {spec.title && <figcaption className="mb-2 text-sm font-medium">{spec.title}</figcaption>}
      <div className="h-64 w-full">
        <ResponsiveContainer width="100%" height="100%">
          {pie ? (
            <PieChart>
              <Pie data={data} dataKey={yKeys[0]} nameKey={xKey} innerRadius={spec.type === 'donut' ? 50 : 0} outerRadius={90} paddingAngle={2} label>
                {data.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
              </Pie>
              <Tooltip {...tip} /><Legend />
            </PieChart>
          ) : spec.type === 'line' ? (
            <LineChart data={data}><CartesianGrid stroke="#27273f" strokeDasharray="3 3" /><XAxis dataKey={xKey} {...axis} /><YAxis {...axis} /><Tooltip {...tip} />{yKeys.length > 1 && <Legend />}
              {yKeys.map((k, i) => <Line key={k} dataKey={k} stroke={COLORS[i % COLORS.length]} strokeWidth={2} dot={{ r: 3 }} />)}</LineChart>
          ) : spec.type === 'area' ? (
            <AreaChart data={data}><CartesianGrid stroke="#27273f" strokeDasharray="3 3" /><XAxis dataKey={xKey} {...axis} /><YAxis {...axis} /><Tooltip {...tip} />{yKeys.length > 1 && <Legend />}
              {yKeys.map((k, i) => <Area key={k} dataKey={k} stroke={COLORS[i % COLORS.length]} fill={COLORS[i % COLORS.length]} fillOpacity={0.25} />)}</AreaChart>
          ) : (
            <BarChart data={data}><CartesianGrid stroke="#27273f" strokeDasharray="3 3" /><XAxis dataKey={xKey} {...axis} /><YAxis {...axis} /><Tooltip {...tip} cursor={{ fill: 'rgb(255 255 255 / 0.05)' }} />{yKeys.length > 1 && <Legend />}
              {yKeys.map((k, i) => <Bar key={k} dataKey={k} fill={COLORS[i % COLORS.length]} radius={[4, 4, 0, 0]} />)}</BarChart>
          )}
        </ResponsiveContainer>
      </div>
    </figure>
  )
}
