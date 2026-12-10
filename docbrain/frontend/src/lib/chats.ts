import { useCallback, useEffect, useState } from 'react'

export type Msg = { role: 'user' | 'assistant'; text: string; sources?: string[]; model?: string | null; reason?: string | null; key?: string | null; skipped?: number; images?: number; tokens?: number | null; switched?: number; error?: boolean; ms?: number; web?: { name: string; url: string; title: string }[]; files?: string[]; steps?: { title: string; detail?: string }[]; thoughtMs?: number; at?: number; exportOf?: string; exportFormats?: string[] }
export type Chat = { id: string; title: string; updated: number; msgs: Msg[] }

const KEY = 'docbrain.chats'
const load = (): Chat[] => { try { const c = JSON.parse(localStorage.getItem(KEY) || '[]'); return Array.isArray(c) ? c : [] } catch { return [] } }
const newId = () => (crypto.randomUUID ? crypto.randomUUID() : String(Date.now() + Math.random()))
export const titleOf = (msgs: Msg[]) => (msgs.find((m) => m.role === 'user')?.text ?? 'New chat').replace(/\s+/g, ' ').slice(0, 48)

/** Conversations kept in this browser. A new chat only appears in the list once it has a message. */
export function useChats() {
  const [chats, setChats] = useState<Chat[]>(load)
  const [activeId, setActiveId] = useState<string>(() => newId())
  useEffect(() => { try { localStorage.setItem(KEY, JSON.stringify(chats.slice(0, 100))) } catch { /* storage full: keep working in memory */ } }, [chats])

  const save = useCallback((id: string, msgs: Msg[]) => {
    if (!msgs.length) return
    setChats((cs) => {
      const rest = cs.filter((c) => c.id !== id)
      const old = cs.find((c) => c.id === id)
      return [{ id, title: old?.title ?? titleOf(msgs), updated: Date.now(), msgs }, ...rest].sort((a, b) => b.updated - a.updated)
    })
  }, [])
  const remove = useCallback((id: string) => { setChats((cs) => cs.filter((c) => c.id !== id)); setActiveId((a) => (a === id ? newId() : a)) }, [])
  const rename = useCallback((id: string, title: string) => setChats((cs) => cs.map((c) => (c.id === id ? { ...c, title: title.trim() || c.title } : c))), [])
  const newChat = useCallback(() => setActiveId(newId()), [])
  const clearAll = useCallback(() => { setChats([]); setActiveId(newId()) }, [])
  return { chats, activeId, setActiveId, newChat, save, remove, rename, clearAll }
}

export function groupByDay(chats: Chat[]) {
  const day = 86400000, start = new Date().setHours(0, 0, 0, 0)
  const groups: [string, Chat[]][] = [['Today', []], ['Yesterday', []], ['Previous 7 days', []], ['Older', []]]
  for (const c of chats) groups[c.updated >= start ? 0 : c.updated >= start - day ? 1 : c.updated >= start - 7 * day ? 2 : 3][1].push(c)
  return groups.filter(([, l]) => l.length)
}
