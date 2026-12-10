import { LogOut, MessageSquare, Pencil, Plus, Search, Trash2, UserRound } from 'lucide-react'
import { useState } from 'react'
import { groupByDay, type Chat } from '@/lib/chats'
import { cn } from '@/lib/utils'

type Props = { chats: Chat[]; activeId: string; showActive: boolean; onSelect: (id: string) => void; onNew: () => void; onDelete: (id: string) => void; onRename: (id: string, t: string) => void; onClearAll: () => void; account?: { user: string | null; onSignOut: () => void } }

export function ChatHistory({ chats, activeId, showActive, onSelect, onNew, onDelete, onRename, onClearAll, account }: Props) {
  const [filter, setFilter] = useState('')
  const [editing, setEditing] = useState<string | null>(null)
  const shown = chats.filter((c) => !filter || c.title.toLowerCase().includes(filter.toLowerCase()) || c.msgs.some((m) => m.text.toLowerCase().includes(filter.toLowerCase())))

  return (
    <aside className="glass flex h-full w-full min-w-0 flex-col gap-3 overflow-hidden border-r border-border p-4" aria-label="Chat history">
      <h1 className="text-lg font-semibold"><span className="gradient-text">DocBrain</span></h1>
      <button onClick={onNew} className="flex items-center justify-center gap-2 rounded-xl bg-primary px-3 py-2 text-sm font-medium text-primary-foreground transition hover:opacity-90"><Plus className="size-4" />New chat</button>
      <label className="relative block">
        <Search className="pointer-events-none absolute left-2.5 top-2.5 size-4 text-muted-foreground" />
        <input aria-label="Search chats" value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="Search chats" className="h-9 w-full rounded-lg border border-border bg-background/60 pl-8 pr-2 text-sm outline-none focus:border-primary" />
      </label>

      <nav className="min-h-0 flex-1 space-y-3 overflow-auto" aria-label="Previous chats">
        {!chats.length && <p className="px-1 text-sm text-muted-foreground">Your conversations will appear here.</p>}
        {chats.length > 0 && !shown.length && <p className="px-1 text-sm text-muted-foreground">No chats match.</p>}
        {groupByDay(shown).map(([label, list]) => (
          <div key={label}>
            <p className="mb-1 px-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">{label}</p>
            <ul className="space-y-0.5">
              {list.map((c) => (
                <li key={c.id} className={cn('group flex items-center gap-1 rounded-lg pr-1', showActive && c.id === activeId ? 'bg-primary/20' : 'hover:bg-muted')}>
                  {editing === c.id ? (
                    <input autoFocus defaultValue={c.title} aria-label="Chat name" className="m-1 h-7 min-w-0 flex-1 rounded border border-primary bg-background px-2 text-sm outline-none"
                      onBlur={(e) => { onRename(c.id, e.target.value); setEditing(null) }} onKeyDown={(e) => { if (e.key === 'Enter') (e.target as HTMLInputElement).blur(); if (e.key === 'Escape') setEditing(null) }} />
                  ) : (
                    <button onClick={() => onSelect(c.id)} onDoubleClick={() => setEditing(c.id)} title={`${c.title} (double-click to rename)`} aria-current={showActive && c.id === activeId ? 'true' : undefined}
                      className="flex min-w-0 flex-1 items-center gap-2 px-2 py-1.5 text-left text-sm"><MessageSquare className="size-4 shrink-0 text-muted-foreground" /><span className="truncate">{c.title}</span></button>
                  )}
                  <button aria-label={`Rename ${c.title}`} className="opacity-0 focus:opacity-100 group-hover:opacity-100" onClick={() => setEditing(c.id)}><Pencil className="size-3.5 text-muted-foreground hover:text-foreground" /></button>
                  <button aria-label={`Delete chat ${c.title}`} className="opacity-0 focus:opacity-100 group-hover:opacity-100" onClick={() => onDelete(c.id)}><Trash2 className="size-3.5 text-muted-foreground hover:text-red-400" /></button>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>
      {chats.length > 0 && <button onClick={() => { if (confirm('Delete all chat history from this browser?')) onClearAll() }} className="text-left text-xs text-muted-foreground hover:text-red-400">Clear all chats</button>}
      {account && (
        <div className="mt-auto flex shrink-0 items-center gap-2 border-t border-border pt-3" aria-label="Account">
          <span className="grid size-8 shrink-0 place-items-center rounded-full bg-primary/15 text-primary"><UserRound className="size-4" /></span>
          <span className="min-w-0 flex-1 leading-tight"><span className="block truncate text-sm font-medium">{account.user ?? 'Signed in'}</span><span className="block text-[11px] text-muted-foreground">Signed in</span></span>
          <button type="button" onClick={account.onSignOut} aria-label="Sign out" title="Sign out" className="flex shrink-0 items-center gap-1.5 rounded-lg border border-border px-2.5 py-1.5 text-xs text-muted-foreground transition hover:border-primary hover:text-foreground"><LogOut className="size-3.5" />Sign out</button>
        </div>
      )}
    </aside>
  )
}
