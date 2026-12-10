import { useEffect, useState } from 'react'
import { insights as getInsights, type Doc, type Insights } from '@/api'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

export function Dashboard({ docs, selected }: { docs: Doc[]; selected: number | null }) {
  const [data, setData] = useState<Insights | null>(null)
  const [err, setErr] = useState('')

  useEffect(() => {
    setData(null); setErr('')
    if (selected != null) getInsights(selected).then(setData).catch((e) => setErr(e.message))
  }, [selected])

  const byKind = docs.reduce<Record<string, number>>((a, d) => ({ ...a, [d.kind]: (a[d.kind] ?? 0) + 1 }), {})
  const max = Math.max(1, ...Object.values(byKind))

  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-3">
        <Stat label="Documents" value={docs.length} />
        <Stat label="Characters indexed" value={docs.reduce((a, d) => a + d.chars, 0).toLocaleString()} />
        <Stat label="File types" value={Object.keys(byKind).length} />
      </div>
      <Card>
        <CardHeader><CardTitle>Files by type</CardTitle></CardHeader>
        <CardContent className="space-y-2">
          {Object.entries(byKind).map(([k, n]) => (
            <div key={k} className="flex items-center gap-2 text-sm">
              <span className="w-12 uppercase text-muted-foreground">{k}</span>
              <div className="h-3 rounded bg-primary" style={{ width: `${(n / max) * 100}%` }} />
              <span>{n}</span>
            </div>
          ))}
          {!docs.length && <p className="text-sm text-muted-foreground">Upload a file to get started.</p>}
        </CardContent>
      </Card>
      {err && <p role="alert" className="text-sm text-red-600">{err}</p>}
      {data && (
        <Card>
          <CardHeader><CardTitle>Insights: {data.name}</CardTitle></CardHeader>
          <CardContent className="space-y-3 text-sm">
            {data.ai_error && <p role="alert" className="rounded-md bg-amber-50 p-3 text-amber-800">{data.ai_error}</p>}
            {data.ai_summary && <p className="rounded-md bg-muted p-3">{data.ai_summary}</p>}
            <div className="flex flex-wrap gap-1.5">
              {data.keywords.map((k) => <span key={k} className="rounded-full bg-muted px-2 py-0.5 text-xs">{k}</span>)}
            </div>
            {data.table && (
              <>
                <p className="text-muted-foreground">{data.table.rows} rows · columns: {data.table.columns.join(', ')}</p>
                {Object.keys(data.table.numeric).length > 0 && (
                  <table className="w-full text-left">
                    <thead className="text-muted-foreground"><tr><th>Column</th><th>Min</th><th>Max</th><th>Mean</th><th>Sum</th></tr></thead>
                    <tbody>
                      {Object.entries(data.table.numeric).map(([c, s]) => (
                        <tr key={c} className="border-t border-border"><td className="py-1 font-medium">{c}</td><td>{s.min}</td><td>{s.max}</td><td>{s.mean}</td><td>{s.sum}</td></tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </>
            )}
            <pre className="max-h-40 overflow-auto whitespace-pre-wrap rounded-md bg-muted p-3 text-xs">{data.preview}</pre>
          </CardContent>
        </Card>
      )}
    </div>
  )
}

const Stat = ({ label, value }: { label: string; value: string | number }) => (
  <Card><CardContent className="pt-4"><p className="text-xs text-muted-foreground">{label}</p><p className="text-2xl font-semibold">{value}</p></CardContent></Card>
)
