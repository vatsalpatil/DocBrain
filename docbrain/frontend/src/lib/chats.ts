import { useCallback, useEffect, useRef, useState } from 'react'

export type Msg = { role: 'user' | 'assistant'; text: string; sources?: string[]; model?: string | null; reason?: string | null; key?: string | null; skipped?: number; images?: number; tokens?: number | null; switched?: number; error?: boolean; ms?: number; web?: { name: string; url: string; title: string }[]; files?: string[]; steps?: { title: string; detail?: string }[]; thoughtMs?: number; at?: number; exportOf?: string; exportFormats?: string[] }
export type Chat = { id: string; title: string; updated: number; msgs: Msg[] }

const KEY = 'docbrain.chats' // older versions kept chats in the browser; they are moved to the server once
const legacy = (): Chat[] => { try { const c = JSON.parse(localStorage.getItem(KEY) || '[]'); return Array.isArray(c) ? c : [] } catch { return [] } }
const newId = () => (crypto.randomUUID ? crypto.randomUUID() : String(Date.now() + Math.random()))
export const titleOf = (msgs: Msg[]) => (msgs.find((m) => m.role === 'user')?.text ?? 'New chat').replace(/\s+/g, ' ').slice(0, 48)
const put = (c: Chat) => fetch(`/api/chats/${encodeURIComponent(c.id)}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ title: c.title, updated: c.updated, msgs: c.msgs }) }).catch(() => {})
const fetchAll = (): Promise<Chat[] | null> => fetch('/api/chats').then((r) => (r.ok ? r.json() : null)).catch(() => null)

/** Conversations kept on the server, so everyone who signs in sees the same history. A new chat only appears in the list once it has a message. */
export function useChats() {
  const [chats, setChats] = useState<Chat[]>([])
  const [activeId, setActiveId] = useState<string>(() => newId())

  const activeRef = useRef(activeId)
  useEffect(() => { activeRef.current = activeId }, [activeId])

  useEffect(() => {
    let live = true
    // the chat being typed in stays as it is here; everything else comes from the server
    const merge = (server: Chat[]) => setChats((local) => {
      const mine = local.find((c) => c.id === activeRef.current)
      const rest = server.filter((c) => c.id !== activeRef.current)
      return (mine ? [mine, ...rest] : rest).sort((a, b) => b.updated - a.updated)
    })
    ;(async () => {
      const old = legacy()
      if (old.length) { await Promise.all(old.map(put)); localStorage.removeItem(KEY) }
      const s = await fetchAll(); if (live && s) merge(s)
    })()
    const t = window.setInterval(async () => { const s = await fetchAll(); if (live && s) merge(s) }, 8000)
    return () => { live = false; window.clearInterval(t) }
  }, [])

  const save = useCallback((id: string, msgs: Msg[]) => {
    if (!msgs.length) return
    setChats((cs) => {
      const rest = cs.filter((c) => c.id !== id)
      const old = cs.find((c) => c.id === id)
      const chat = { id, title: old?.title ?? titleOf(msgs), updated: Date.now(), msgs }
      put(chat)
      return [chat, ...rest].sort((a, b) => b.updated - a.updated)
    })
  }, [])
  const remove = useCallback((id: string) => { fetch(`/api/chats/${encodeURIComponent(id)}`, { method: 'DELETE' }).catch(() => {}); setChats((cs) => cs.filter((c) => c.id !== id)); setActiveId((a) => (a === id ? newId() : a)) }, [])
  const rename = useCallback((id: string, title: string) => setChats((cs) => cs.map((c) => { if (c.id !== id) return c; const n = { ...c, title: title.trim() || c.title }; put(n); return n })), [])
  const newChat = useCallback(() => setActiveId(newId()), [])
  const clearAll = useCallback(() => { fetch('/api/chats', { method: 'DELETE' }).catch(() => {}); setChats([]); setActiveId(newId()) }, [])
  return { chats, activeId, setActiveId, newChat, save, remove, rename, clearAll }
}

export function groupByDay(chats: Chat[]) {
  const day = 86400000, start = new Date().setHours(0, 0, 0, 0)
  const groups: [string, Chat[]][] = [['Today', []], ['Yesterday', []], ['Previous 7 days', []], ['Older', []]]
  for (const c of chats) groups[c.updated >= start ? 0 : c.updated >= start - day ? 1 : c.updated >= start - 7 * day ? 2 : 3][1].push(c)
  return groups.filter(([, l]) => l.length)
}
