import { LogOut, UserRound } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Button } from '@/components/ui/button'

/** Who is signed in, and a way to sign out. Only shown when this server has a sign-in. */
export function AccountSection() {
  const [who, setWho] = useState<{ auth: boolean; user: string | null } | null>(null)
  const [busy, setBusy] = useState(false)
  useEffect(() => { fetch('/api/whoami').then((r) => (r.ok ? r.json() : null)).then(setWho).catch(() => setWho(null)) }, [])
  async function signOut() { setBusy(true); try { await fetch('/logout', { method: 'POST' }) } finally { location.href = '/login' } }
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3 rounded-xl border border-border bg-card/60 p-4">
        <span className="grid size-11 place-items-center rounded-full bg-primary/15 text-primary"><UserRound className="size-5" /></span>
        <div className="min-w-0 flex-1"><p className="text-sm font-medium">{who?.auth ? `Signed in as ${who.user ?? 'user'}` : 'No sign-in on this server'}</p>
          <p className="text-xs text-muted-foreground">{who?.auth ? 'Signing out ends this browser session. Apps connected through MCP keep their own access until you remove them there.' : 'This copy runs without a password (local use), so there is nothing to sign out of.'}</p></div>
        {who?.auth && <Button variant="outline" onClick={signOut} disabled={busy} className="gap-2"><LogOut className="size-4" />Sign out</Button>}
      </div>
    </div>
  )
}
