import { useEffect, useState } from 'react'
import { getUsage, type Usage } from '@/api'

/** Polls /api/usage so token stats stay live; also refreshes immediately on the 'usage-changed' event (after each chat). */
export function useUsage(everyMs = 3000, active = true) {
  const [usage, setUsage] = useState<Usage | null>(null)
  useEffect(() => {
    if (!active) return
    let live = true
    const load = () => getUsage().then((u) => live && setUsage(u)).catch(() => {})
    load()
    const t = window.setInterval(load, everyMs)
    window.addEventListener('usage-changed', load)
    return () => { live = false; window.clearInterval(t); window.removeEventListener('usage-changed', load) }
  }, [everyMs, active])
  return usage
}

export const fmt = (n: number | null | undefined) => (n == null ? '-' : n >= 1e6 ? `${(n / 1e6).toFixed(2)}M` : n >= 1e4 ? `${(n / 1e3).toFixed(1)}k` : n.toLocaleString())
