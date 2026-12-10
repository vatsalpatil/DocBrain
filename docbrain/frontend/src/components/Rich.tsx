import { Download, FileDown, FileText } from 'lucide-react'
import { isValidElement, useEffect, useId, useState, type ReactNode } from 'react'
import Markdown, { type Components } from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { downloadExport, saveBlob } from '@/api'

const MIME: Record<string, string> = { md: 'text/markdown', txt: 'text/plain', csv: 'text/csv;charset=utf-8', json: 'application/json', html: 'text/html' }

/** LLMs often leave special characters unquoted in node labels; quote them. */
function repair(code: string) {
  return code
    .replace(/\[([^\]"\n]*[()<>{}&#;:][^\]"\n]*)\]/g, (_, t) => `["${t.replace(/"/g, "'")}"]`)
    .replace(/\{([^}"\n]*[()<>&#;:][^}"\n]*)\}/g, (_, t) => `{"${t.replace(/"/g, "'")}"}`)
}

function Mermaid({ code }: { code: string }) {
  const id = 'm' + useId().replace(/:/g, '')
  const [svg, setSvg] = useState('')
  const [err, setErr] = useState('')
  useEffect(() => {
    let live = true
    import('mermaid').then(async ({ default: mermaid }) => {
      mermaid.initialize({ startOnLoad: false, theme: 'dark', securityLevel: 'strict' })
      for (const [n, src] of [code, repair(code)].entries()) {
        try { const r = await mermaid.render(id + n, src); if (live) { setSvg(r.svg); setErr('') } return }
        catch (e) { if (n === 1 && live) setErr((e as Error).message) }
      }
    })
    return () => { live = false }
  }, [code, id])
  if (err) return <details className="text-xs text-amber-300"><summary>Diagram could not be drawn - show source</summary><pre>{code}</pre></details>
  return (
    <figure className="rounded-lg border border-border bg-black/30 p-3">
      <div className="overflow-auto [&_svg]:mx-auto [&_svg]:h-auto [&_svg]:max-w-full" dangerouslySetInnerHTML={{ __html: svg }} />
      {svg && <button className="mt-2 text-xs text-muted-foreground hover:text-foreground" onClick={() => saveBlob(new Blob([svg], { type: 'image/svg+xml' }), 'diagram.svg')}>Download SVG</button>}
    </figure>
  )
}

function FileCard({ name, content }: { name: string; content: string }) {
  const ext = name.split('.').pop()?.toLowerCase() ?? 'txt'
  return (
    <div className="flex items-center gap-3 rounded-lg border border-border bg-muted p-3">
      <FileText className="size-5 text-accent" />
      <div className="min-w-0 flex-1"><p className="truncate text-sm font-medium">{name}</p><p className="text-xs text-muted-foreground">{content.length.toLocaleString()} characters</p></div>
      <button onClick={() => saveBlob(new Blob([content], { type: MIME[ext] ?? 'text/plain' }), name)} className="flex items-center gap-1.5 rounded-md bg-primary px-3 py-1.5 text-xs text-white"><Download className="size-3.5" />Download</button>
    </div>
  )
}

const text = (n: ReactNode): string => (typeof n === 'string' ? n : Array.isArray(n) ? n.map(text).join('') : isValidElement(n) ? text((n.props as { children?: ReactNode }).children) : '')

const components: Components = {
  pre: ({ children }) => {
    const el = Array.isArray(children) ? children[0] : children
    const cls = isValidElement(el) ? ((el.props as { className?: string }).className ?? '') : ''
    const body = text(children).replace(/\n$/, '')
    if (cls.includes('language-mermaid')) return <Mermaid code={body} />
    const f = cls.match(/language-file:(\S+)/)
    if (f) return <FileCard name={f[1]} content={body} />
    return <pre>{children}</pre>
  },
  table: ({ children }) => <div className="overflow-auto"><table>{children}</table></div>,
}

export function Rich({ children }: { children: string }) {
  return <Markdown remarkPlugins={[remarkGfm]} components={components}>{children}</Markdown>
}

/** Download-as menu for a whole answer. */
export function ExportBar({ content }: { content: string }) {
  const [busy, setBusy] = useState('')
  const hasTable = /\n\s*\|?\s*:?-{2,}/.test(content)
  const go = async (fmt: string) => { setBusy(fmt); try { await downloadExport(fmt, content, 'docbrain-answer') } finally { setBusy('') } }
  return (
    <div className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
      <FileDown className="size-3.5" />
      {['docx', 'pdf', 'md', ...(hasTable ? ['xlsx', 'csv'] : [])].map((f) => (
        <button key={f} disabled={!!busy} onClick={() => go(f)} className="rounded-full border border-border px-2 py-0.5 uppercase hover:border-primary hover:text-foreground disabled:opacity-50">{busy === f ? '…' : f}</button>
      ))}
    </div>
  )
}
