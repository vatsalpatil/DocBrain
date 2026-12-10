import { Check, Copy } from 'lucide-react'
import { useEffect, useState } from 'react'
import { getMcpInfo, saveSettings, type McpInfo, type Settings } from '@/api'

function Snippet({ label, text }: { label: string; text: string }) {
  const [done, setDone] = useState(false)
  return (
    <div>
      <div className="mb-1 flex items-center justify-between text-xs text-muted-foreground"><span>{label}</span>
        <button type="button" onClick={async () => { try { await navigator.clipboard.writeText(text) } catch { /* ignore */ } setDone(true); setTimeout(() => setDone(false), 1500) }} className="flex items-center gap-1 hover:text-foreground">{done ? <Check className="size-3.5" /> : <Copy className="size-3.5" />}{done ? 'Copied' : 'Copy'}</button></div>
      <pre className="overflow-auto rounded-lg border border-border bg-background/60 p-3 text-xs">{text}</pre>
    </div>
  )
}

/** Connect Claude Code, Claude Desktop or any MCP client to the documents stored here. */
export function McpSection({ settings, onSettings }: { settings: Settings | null; onSettings: (s: Settings) => void }) {
  const [info, setInfo] = useState<McpInfo | null>(null)
  const [err, setErr] = useState('')
  useEffect(() => { getMcpInfo().then(setInfo).catch((e) => setErr((e as Error).message)) }, [settings?.mcp_enabled])
  const url = `${location.origin}/mcp`
  const auth = info?.password_required ? ' --header "Authorization: Bearer YOUR_PASSWORD"' : ''
  const on = settings?.mcp_enabled ?? true
  return (
    <div className="space-y-4">
      <label className="flex items-start gap-3 text-sm">
        <input type="checkbox" className="mt-1 size-4 accent-[var(--color-primary)]" checked={on} onChange={async (e) => onSettings(await saveSettings({ mcp_enabled: e.target.checked }))} />
        <span><b>Allow MCP connections</b><br /><span className="text-muted-foreground">Lets other AI apps search and ask your documents through this server. {info?.password_required ? 'Requests must carry the site password.' : 'No site password is set: anyone who can reach this address could connect. Set DOCBRAIN_PASSWORD on a public server.'}</span></span>
      </label>
      {err && <p role="alert" className="text-sm text-red-400">{err}</p>}
      <div className="rounded-xl border border-primary/30 bg-primary/10 p-3 text-sm">
        <b>Easiest way:</b> in Claude (Settings → Connectors → Add custom connector) or any app that supports remote MCP, paste the address below. {info?.password_required ? 'A DocBrain sign-in page opens in your browser; enter the password there and the connection completes by itself.' : 'No password is set, so it connects straight away.'}
      </div>
      <Snippet label="Server address (streamable HTTP)" text={url} />
      <p className="text-xs text-muted-foreground">Prefer a command line or a script? These send the password directly instead of opening the sign-in page.</p>
      <Snippet label="Claude Code" text={`claude mcp add --transport http docbrain ${url}${auth}`} />
      <Snippet label="Claude Desktop (needs Node; uses the mcp-remote helper)" text={JSON.stringify({ mcpServers: { docbrain: { command: 'npx', args: ['-y', 'mcp-remote', url, ...(info?.password_required ? ['--header', 'Authorization: Bearer YOUR_PASSWORD'] : [])] } } }, null, 2)} />
      <Snippet label="On your own computer instead (stdio)" text={'{"command": "python", "args": ["<path>/backend/mcp_server.py"]}'} />
      <div>
        <p className="mb-2 text-sm font-medium">Tools offered ({info?.tools.length ?? 0})</p>
        <ul className="grid gap-1.5 sm:grid-cols-2">
          {info?.tools.map((t) => <li key={t.name} className="rounded-lg border border-border bg-card/60 px-3 py-2 text-sm"><code className="text-primary">{t.name}</code><p className="text-xs text-muted-foreground">{t.description}</p></li>)}
        </ul>
      </div>
    </div>
  )
}
