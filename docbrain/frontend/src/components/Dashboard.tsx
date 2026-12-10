import { BarChart3, Database, FileText, Sparkles } from 'lucide-react'
import { useEffect, useState } from 'react'
import { insights as getInsights, summary as getSummary, type Doc, type Insights } from '@/api'
import { Rich } from '@/components/Rich'
import { UsageDonut } from '@/components/UsageDonut'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

const ACTIONS = ['Summarize', 'Key figures and dates', 'Action items and decisions']

export function Dashboard({ docs, selected, onAsk, onView }: { docs: Doc[]; selected: number | null; onAsk: (q: string) => void; onView: (id: number) => void }) {
  const [data, setData] = useState<Insights | null>(null)
  const [err, setErr] = useState('')
  const [ai, setAi] = useState<{ ai_summary: string | null; ai_error: string | null } | 'loading' | null>(null)

  useEffect(() => {
    setData(null); setErr(''); setAi(null)
    if (selected == null) return
    let live = true
    getInsights(selected).then((d) => live && setData(d)).catch((e) => live && setErr(e.message))
    setAi('loading')
    getSummary(selected).then((a) => live && setAi(a)).catch(() => live && setAi(null))
    return () => { live = false }
  }, [selected])

  const byKind = docs.reduce<Record<string, number>>((a, d) => ({ ...a, [d.kind]: (a[d.kind] ?? 0) + 1 }), {})
  const max = Math.max(1, ...Object.values(byKind))
  const name = docs.find((d) => d.id === selected)?.name

  return (
    <div className="mx-auto w-full max-w-5xl space-y-5">
      <div>
        <h2 className="text-2xl font-semibold"><span className="gradient-text">Your data, at a glance</span></h2>
        <p className="text-sm text-muted-foreground">Everything you upload is indexed and ready to question.</p>
      </div>
      <div className="grid gap-4 sm:grid-cols-3">
        <Stat icon={<FileText className="size-4" />} label="Documents" value={docs.length} />
        <Stat icon={<Database className="size-4" />} label="Characters indexed" value={docs.reduce((a, d) => a + d.chars, 0).toLocaleString()} />
        <Stat icon={<BarChart3 className="size-4" />} label="File types" value={Object.keys(byKind).length} />
      </div>

      {name && (
        <Card className="glass border-primary/40">
          <CardContent className="flex flex-wrap items-center gap-2 pt-4">
            <Sparkles className="size-4 text-accent" />
            <span className="mr-2 text-sm">Ask AI about <b>{name}</b>:</span>
            <button onClick={() => selected != null && onView(selected)} className="rounded-full bg-primary px-3 py-1 text-xs text-white">Open preview</button>
            {ACTIONS.map((a) => (
              <button key={a} onClick={() => onAsk(`${a} - for the file "${name}"`)} className="rounded-full border border-border bg-muted px-3 py-1 text-xs transition hover:border-primary">{a}</button>
            ))}
          </CardContent>
        </Card>
      )}

      <Card className="glass">
        <CardHeader><CardTitle>AI usage</CardTitle></CardHeader>
        <CardContent><UsageDonut /></CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="glass">
          <CardHeader><CardTitle>Files by type</CardTitle></CardHeader>
          <CardContent className="space-y-2">
            {Object.entries(byKind).map(([k, n]) => (
              <div key={k} className="flex items-center gap-2 text-sm">
                <span className="w-10 text-xs uppercase text-muted-foreground">{k}</span>
                <div className="h-2.5 rounded-full bg-gradient-to-r from-primary to-accent" style={{ width: `${(n / max) * 100}%` }} />
                <span className="text-xs">{n}</span>
              </div>
            ))}
            {!docs.length && <p className="text-sm text-muted-foreground">Upload a file to get started.</p>}
          </CardContent>
        </Card>

        <Card className="glass lg:col-span-2">
          <CardHeader><CardTitle>{data ? `Insights: ${data.name}` : 'Insights'}</CardTitle></CardHeader>
          <CardContent className="space-y-3 text-sm">
            {err && <p role="alert" className="text-red-400">{err}</p>}
            {!data && !err && <p className="text-muted-foreground">{docs.length ? 'Loading…' : 'Select a document to see keywords, statistics and an AI summary.'}</p>}
            {ai === 'loading' && <p className="animate-pulse text-xs text-muted-foreground">Writing AI summary…</p>}
            {ai && ai !== 'loading' && ai.ai_error && <p role="alert" className="rounded-lg bg-amber-500/10 p-3 text-amber-300">{ai.ai_error}</p>}
            {ai && ai !== 'loading' && ai.ai_summary && <div className="md rounded-lg border border-primary/30 bg-primary/10 p-3"><Rich>{ai.ai_summary}</Rich></div>}
            {data && (
              <>
                <div className="flex flex-wrap gap-1.5">
                  {data.keywords.map((k) => <span key={k} className="rounded-full border border-border bg-muted px-2.5 py-0.5 text-xs">{k}</span>)}
                </div>
                {data.table && (
                  <>
                    <p className="text-muted-foreground">{data.table.rows} rows · columns: {data.table.columns.join(', ')}</p>
                    {Object.keys(data.table.numeric).length > 0 && (
                      <table className="w-full text-left">
                        <thead className="text-xs text-muted-foreground"><tr><th>Column</th><th>Min</th><th>Max</th><th>Mean</th><th>Sum</th></tr></thead>
                        <tbody>
                          {Object.entries(data.table.numeric).map(([c, s]) => (
                            <tr key={c} className="border-t border-border"><td className="py-1.5 font-medium">{c}</td><td>{s.min}</td><td>{s.max}</td><td>{s.mean}</td><td>{s.sum}</td></tr>
                          ))}
                        </tbody>
                      </table>
                    )}
                  </>
                )}
                <pre className="max-h-40 overflow-auto whitespace-pre-wrap rounded-lg bg-black/30 p-3 text-xs text-muted-foreground">{data.preview}</pre>
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}

const Stat = ({ icon, label, value }: { icon: React.ReactNode; label: string; value: string | number }) => (
  <Card className="glass"><CardContent className="pt-4">
    <p className="flex items-center gap-1.5 text-xs text-muted-foreground">{icon}{label}</p>
    <p className="mt-1 text-3xl font-semibold">{value}</p>
  </CardContent></Card>
)
