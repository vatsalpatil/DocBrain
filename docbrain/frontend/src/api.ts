export type Doc = { id: number; name: string; kind: string; chars: number; added: number }
export type NumStat = { count: number; min: number; max: number; mean: number; sum: number }
export type Insights = {
  id: number; name: string; chars: number; keywords: string[]; preview: string; ai_summary: string | null; ai_error?: string
  table: { rows: number; columns: string[]; numeric: Record<string, NumStat> } | null
}
export type Answer = { answer: string; model: string | null; sources: { doc_id: number; name: string }[] }

export const MAX_MB = 50
export const ACCEPT = '.pdf,.docx,.pptx,.xlsx,.xlsm,.csv,.tsv,.json,.txt,.md,.mp3,.wav,.m4a,.mp4,.mov,.jpg,.jpeg,.png'

async function j<T>(r: Response): Promise<T> {
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail ?? `Request failed (${r.status})`)
  return r.json()
}

export const listDocs = () => fetch('/api/documents').then(j<Doc[]>)
export const deleteDoc = (id: number) => fetch(`/api/documents/${id}`, { method: 'DELETE' }).then(j)
export const insights = (id: number) => fetch(`/api/documents/${id}/insights`).then(j<Insights>)
export const ask = (question: string) =>
  fetch('/api/ask', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question }) }).then(j<Answer>)

export function upload(file: File) {
  if (file.size > MAX_MB * 1024 * 1024) return Promise.reject(new Error(`${file.name}: larger than ${MAX_MB} MB`))
  const f = new FormData()
  f.append('file', file)
  return fetch('/api/upload', { method: 'POST', body: f }).then(j)
}

export type Settings = { has_key: boolean; key_hint: string; model: string }
export const getSettings = () => fetch('/api/settings').then(j<Settings>)
export const saveSettings = (s: { openrouter_key?: string; model?: string }) =>
  fetch('/api/settings', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(s) }).then(j<Settings>)

export type ModelInfo = { id: string; name: string; free: boolean; context: number | null }
export const listModels = () => fetch('/api/models').then(j<ModelInfo[]>)


export type StreamEvent =
  | { type: 'sources'; sources: string[] }
  | { type: 'token'; text: string }
  | { type: 'done'; model: string | null }
  | { type: 'error'; message: string }

/** Streams an answer; calls onEvent for every server-sent event. Abort with the signal. */
export async function askStream(
  question: string,
  history: { role: string; content: string }[],
  onEvent: (e: StreamEvent) => void,
  signal?: AbortSignal,
) {
  const r = await fetch('/api/ask/stream', {
    method: 'POST', signal, headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, history }),
  })
  if (!r.ok || !r.body) throw new Error(`Request failed (${r.status})`)
  const reader = r.body.getReader()
  const dec = new TextDecoder()
  let buf = ''
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    buf += dec.decode(value, { stream: true })
    const parts = buf.split('\n\n')
    buf = parts.pop() ?? ''
    for (const p of parts) if (p.startsWith('data: ')) onEvent(JSON.parse(p.slice(6)))
  }
}

export async function downloadExport(format: string, content: string, filename: string) {
  const r = await fetch('/api/export', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ format, content, filename }) })
  if (!r.ok) throw new Error(`Export failed (${r.status})`)
  saveBlob(await r.blob(), `${filename}.${format}`)
}

export function saveBlob(blob: Blob, name: string) {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}

export const transcribe = async (blob: Blob) => {
  const f = new FormData()
  f.append('file', blob, `rec.${blob.type.includes('mp4') ? 'mp4' : blob.type.includes('ogg') ? 'ogg' : 'webm'}`)
  return fetch('/api/transcribe', { method: 'POST', body: f }).then(j<{ text: string }>)
}
