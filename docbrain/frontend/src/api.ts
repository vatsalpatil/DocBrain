export type Doc = { id: number; name: string; kind: string; chars: number; added: number; folder_id: number | null }
export type Folder = { id: number; name: string; parent_id: number | null }
export type NumStat = { count: number; min: number; max: number; mean: number; sum: number }
export type Insights = {
  id: number; name: string; chars: number; keywords: string[]; preview: string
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
const send = (method: string, url: string, body?: unknown) =>
  fetch(url, { method, headers: { 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) }).then(j)
export const listFolders = () => fetch('/api/folders').then(j<Folder[]>)
export const createFolder = (name: string, parent_id: number | null) => send('POST', '/api/folders', { name, parent_id })
export const renameFolder = (id: number, name: string) => send('PATCH', `/api/folders/${id}`, { name })
export const moveFolder = (id: number, parent_id: number | null) => send('PATCH', `/api/folders/${id}`, parent_id == null ? { move_to_root: true } : { parent_id })
export const deleteFolder = (id: number) => send('DELETE', `/api/folders/${id}`)
export const moveDoc = (id: number, folder_id: number | null) => send('PATCH', `/api/documents/${id}`, { folder_id })
export const deleteDoc = (id: number) => fetch(`/api/documents/${id}`, { method: 'DELETE' }).then(j)
export const insights = (id: number) => fetch(`/api/documents/${id}/insights`).then(j<Insights>)
export const summary = (id: number) => fetch(`/api/documents/${id}/summary`).then(j<{ ai_summary: string | null; ai_error: string | null }>)
export const ask = (question: string) =>
  fetch('/api/ask', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question }) }).then(j<Answer>)

/** Uploads a file and reports progress: 'sending' with 0..1 while the bytes go up, then 'processing' (the server reads the file; audio and video are transcribed, which takes a while). */
export function upload(file: File, folderId: number | null = null, onPhase?: (phase: 'sending' | 'processing', frac: number) => void) {
  if (file.size > MAX_MB * 1024 * 1024) return Promise.reject(new Error(`${file.name}: larger than ${MAX_MB} MB`))
  const f = new FormData()
  f.append('file', file)
  if (folderId != null) f.append('folder_id', String(folderId))
  return new Promise<unknown>((resolve, reject) => {
    const x = new XMLHttpRequest()
    x.open('POST', '/api/upload')
    x.upload.onprogress = (e) => { if (e.lengthComputable) onPhase?.('sending', e.loaded / e.total) }
    x.upload.onload = () => onPhase?.('processing', 1)
    x.onerror = () => reject(new Error('Network error: the upload did not reach the server'))
    x.ontimeout = () => reject(new Error('The server took too long to answer'))
    x.onload = () => {
      let body: any = null // eslint-disable-line @typescript-eslint/no-explicit-any
      try { body = JSON.parse(x.responseText) } catch { /* not JSON */ }
      if (x.status >= 200 && x.status < 300) resolve(body)
      else reject(new Error(body?.detail ? (typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)) : `Request failed (${x.status})`))
    }
    x.send(f)
  })
}

export type KeyInfo = { id: string; label: string; hint: string; enabled: boolean; exhausted: boolean }
export type Settings = { keys: KeyInfo[]; has_key: boolean; model: string; model_mode: 'auto' | 'manual'; prefer_free: boolean; token_budget: number; memory: boolean; tracking: boolean; mcp_enabled: boolean }
export const getSettings = () => fetch('/api/settings').then(j<Settings>)
export const saveSettings = (body: { model?: string; model_mode?: 'auto' | 'manual'; prefer_free?: boolean; token_budget?: number; memory?: boolean; tracking?: boolean; mcp_enabled?: boolean }) =>
  fetch('/api/settings', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(j<Settings>)
export const addKey = (key: string, label: string) =>
  fetch('/api/keys', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ key, label }) }).then(j<Settings>)
export const patchKey = (id: string, body: { enabled?: boolean; label?: string }) =>
  fetch(`/api/keys/${id}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(j<Settings>)
export const revealKey = (id: string) => fetch(`/api/keys/${id}/reveal`).then(j<{ key: string }>)
export const removeKey = (id: string) => fetch(`/api/keys/${id}`, { method: 'DELETE' }).then(j<Settings>)

export type KeyUsage = {
  id: string; label: string; enabled: boolean; requests: number; prompt_tokens: number; completion_tokens: number
  errors: number; last_error: string | null; exhausted: boolean
  remote: { ok: boolean; error?: string; limit?: number | null; remaining?: number | null; usage?: number; daily?: number; free_tier?: boolean }
}
export type Usage = { keys: KeyUsage[]; total_tokens: number; at: number; token_budget: number }
export const resetUsage = () => fetch('/api/usage/reset', { method: 'POST' }).then(j<{ ok: boolean }>)
export const getUsage = () => fetch('/api/usage').then(j<Usage>)

export type ModelInfo = { id: string; name: string; free: boolean; context: number | null; input?: string[] }
export const listModels = () => fetch('/api/models').then(j<ModelInfo[]>)


export type StreamEvent =
  | { type: 'sources'; sources: string[] }
  | { type: 'step'; title: string; detail?: string }
  | { type: 'token'; text: string }
  | { type: 'done'; model: string | null; reason?: string | null; key?: string | null; tokens?: number | null; switched?: number; skipped?: number; images?: number; cited?: string[]; web?: { name: string; url: string; title: string }[] }
  | { type: 'error'; message: string }

/** Streams an answer; calls onEvent for every server-sent event. Abort with the signal. */
export async function askStream(
  question: string,
  history: { role: string; content: string }[],
  onEvent: (e: StreamEvent) => void,
  signal?: AbortSignal,
  scope: Scope = { folders: [], docs: [] },
  web = false,
) {
  const r = await fetch('/api/ask/stream', {
    method: 'POST', signal, headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, history, folder_ids: scope.folders, doc_ids: scope.docs, web }),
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

export const transcribe = async (blob: Blob, language?: string, final = false, hint = '', sticky = false) => {
  const f = new FormData()
  f.append('file', blob, `rec.${blob.type.includes('mp4') ? 'mp4' : blob.type.includes('ogg') ? 'ogg' : 'webm'}`)
  const q = new URLSearchParams()
  if (language && language !== 'auto') q.set('language', language); else if (hint) { q.set('hint', hint); if (sticky) q.set('sticky', 'true') }     // hint: the language of the last sentence, tried first so Auto needs one pass
  if (final) q.set('final', 'true')
  return fetch('/api/transcribe' + (q.size ? `?${q}` : ''), { method: 'POST', body: f }).then(j<{ text: string; language?: string; silent?: boolean; poor?: boolean }>)
}

export const refineText = async (blob: Blob, language: string) => {
  const f = new FormData(); f.append('file', blob, 'rec.wav')
  return fetch(`/api/transcribe/refine?language=${language}`, { method: 'POST', body: f }).then(j<{ text: string; model?: string | null }>)
}

export type Preview = {
  id: number; name: string; kind: string; has_original: boolean; text: string; truncated: boolean; note?: string
  type: 'pdf' | 'image' | 'audio' | 'video' | 'table' | 'slides' | 'markdown' | 'json' | 'text'
  content?: string
  sheets?: { name: string; rows: string[][] }[]
  slides?: { n: number; title: string; text: string[]; tables: string[][][]; notes: string }[]
}
export const preview = (id: number) => fetch(`/api/documents/${id}/preview`).then(j<Preview>)
export const fileUrl = (id: number, download = false) => `/api/documents/${id}/file${download ? '?download=true' : ''}`

/** What chat works on: empty lists = all documents. */
export type Scope = { folders: number[]; docs: number[] }

/** Starts loading the speech model on the server so the first dictation chunk is fast. */
export const warmupSTT = () => fetch('/api/transcribe/warmup', { method: 'POST' }).catch(() => {})

export type MemoryNote = { id: number; topic: string; fact: string; sources: string[]; origin: string; created: number; used: number }
export const getMemory = () => fetch('/api/memory').then(j<MemoryNote[]>)
export const deleteMemory = (id?: number) => fetch(id ? `/api/memory/${id}` : '/api/memory', { method: 'DELETE' }).then(j<{ ok: boolean }>)
export type McpInfo = { enabled: boolean; path: string; password_required: boolean; tools: { name: string; description: string }[] }
export const getMcpInfo = () => fetch('/api/mcp/info').then(j<McpInfo>)
export type Activity = {
  tracking: boolean
  summary: { documents: number; folders: number; chunks: number; characters: number; memory_notes: number; storage_bytes: number; events: Record<string, { n: number; tokens: number; today: number }> }
  recent: { ts: number; kind: string; detail: string; tokens: number; ms: number }[]
}
export const getActivity = () => fetch('/api/activity').then(j<Activity>)
export const clearActivity = () => fetch('/api/activity', { method: 'DELETE' }).then(j<{ ok: boolean }>)

// ---- Voice Lab
export type VoiceSegment = { start: number; end: number; text: string; en: string; emotion: string; emoji: string; confidence: number; arousal: number; valence: number; valence_tone: number; text_sentiment: number; unsure?: boolean }
export type VoiceReport = {
  name: string; language: string; language_name: string; language_probability: number | null; language_confident?: boolean; accuracy_level?: string; accuracy_lowered?: string | null; language_runner_up?: string | null; recording_quality_warning?: boolean; audio_quality?: { level_db: number; gain_db: number; clipped_pct: number; too_quiet: boolean; silent: boolean; noisy: boolean }; sentiment_by?: string; unsure_segments?: number; duration: number; model: string; translation_engine: string | null; ai_used: boolean; doc_id?: number
  overall: { emotion: string; emoji: string; confidence: number; arousal: number; valence: number; sentiment: string; energy_trend: string }
  stats: { speech_seconds: number; pause_seconds: number; words_per_minute: number; pitch_hz: number | null; pitch_variation_semitones: number; loudness_db: number; segments: number }
  distribution: { emotion: string; emoji: string; share: number }[]
  arc?: { emotion: string; emoji: string; start: number; end: number }[]
  timeline?: { start: number; end: number; arousal: number; valence: number; emotion: string }[]
  mismatches: { index: number; time: string; words: string; tone: string; text: string }[]
  summary: string; key_points: string[]; action_items: string[]; topics: string[]; segments: VoiceSegment[]; note: string; markdown: string
}
export type VoiceJob = {
  status: 'running' | 'done' | 'error'; progress: number; stage: string; error?: string; report?: VoiceReport; name?: string; elapsed?: number; duration?: number; model?: string
  partial?: { start: number; end: number; text: string }[]; model_status?: { stage?: string; progress?: number; mb?: number; total_mb?: number; model?: string }
}
export const startVoiceJob = (body: { file?: Blob; fileName?: string; docId?: number; language: string; accuracy: string; translate: boolean; save: boolean }) => {
  const f = new FormData()
  if (body.file) f.append('file', body.file, body.fileName ?? 'recording.webm')
  if (body.docId != null) f.append('doc_id', String(body.docId))
  f.append('language', body.language); f.append('accuracy', body.accuracy); f.append('translate', String(body.translate)); f.append('save', String(body.save))
  return fetch('/api/voice/jobs', { method: 'POST', body: f }).then(j<{ job_id: string }>)
}
export const getVoiceJob = (id: string) => fetch(`/api/voice/jobs/${id}`).then(j<VoiceJob>)
export const getDocVoice = (id: number) => fetch(`/api/documents/${id}/voice`).then(j<VoiceReport>)
/** Start loading (and the first time, downloading) the speech model while the person is still choosing options. */
export const warmupVoice = (language: string, accuracy: string) => {
  const f = new FormData(); f.append('language', language); f.append('accuracy', accuracy)
  return fetch('/api/voice/warmup', { method: 'POST', body: f }).then(j<{ model: string; cached: boolean }>)
}
