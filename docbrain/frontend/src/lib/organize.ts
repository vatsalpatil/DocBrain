import { createFolder, listDocs, listFolders, moveDoc, type Doc, type Folder } from '@/api'

export type Command = { action: 'move' | 'copy'; path: string[]; names: string[] }

const VERB = /\b(move|copy|duplicate|put|save|store|file|organi[sz]e|add|place|keep)\b/i
const MAKE = /\b(?:create|make|new|add)\s+(?:a\s+|an\s+)?(?:new\s+)?folder\s+(?:called|named|with name)?\s*["“'`]?([^"”'`\n]+?)["”'`]?(?=\s+(?:and|then|&|,)\b|\s*[.!?]?$)/i
const INTO = /\b(?:in|into|to|under|inside|within)\s+(?:the\s+|a\s+|new\s+)?(?:folder\s+)?(?:called\s+|named\s+)?["“'`]?([^"”'`\n]+?)["”'`]?(?:\s+folder)?\s*[.!?]*$/i

const norm = (s: string) => s.toLowerCase().replace(/\s+/g, ' ').trim()
const splitPath = (s: string) => s.split(/\s*(?:\/|>|\\|→)\s*/).map((x) => x.trim()).filter(Boolean)
const known = (folders: Folder[], name: string) => folders.some((f) => norm(f.name) === norm(name))

/** Recognises "move/copy these to folder X", "put resume.pdf in HR / Hiring", "create a folder X and put them in it". Plain questions return null. */
export function parseCommand(text: string, folders: Folder[]): Command | null {
  const t = text.trim()
  if (!t || t.length > 300) return null
  const copy = /\b(copy|duplicate)\b/i.test(t)
  const mk = t.match(MAKE)
  if (mk && (VERB.test(t.replace(MAKE, '')) || /^\s*(?:please\s+)?(?:create|make|new|add)\b/i.test(t))) return { action: copy ? 'copy' : 'move', path: splitPath(mk[1]), names: [] }
  const to = t.match(INTO)
  if (!to || !VERB.test(t)) return null
  const path = splitPath(to[1])
  const hasFolderWord = /\bfolder\b/i.test(t)
  if (!path.length || (!hasFolderWord && !known(folders, path[path.length - 1]))) return null
  return { action: copy ? 'copy' : 'move', path, names: [] }
}

/** Finds a folder by path (creating missing levels). Returns the leaf id and what was created. */
async function ensurePath(path: string[]): Promise<{ id: number; created: string[] }> {
  let parent: number | null = null
  const created: string[] = []
  for (const name of path) {
    const fs = await listFolders()
    const hit = fs.find((f) => f.parent_id === parent && norm(f.name) === norm(name))
    if (hit) parent = hit.id
    else { const f = (await createFolder(name, parent)) as Folder; parent = f.id; created.push(name) }
  }
  return { id: parent as number, created }
}

/** Runs a command on the files named in the message, else on the given recent uploads. Returns a plain-language result. */
export async function runCommand(cmd: Command, text: string, recent: number[], selected: number[]): Promise<string> {
  const docs: Doc[] = await listDocs()
  const lower = norm(text)
  const named = docs.filter((d) => { const n = norm(d.name); return lower.includes(n) || lower.includes(n.replace(/\.[a-z0-9]+$/, '')) && n.replace(/\.[a-z0-9]+$/, '').length > 3 })
  const targets = named.length ? named : docs.filter((d) => recent.includes(d.id)).length ? docs.filter((d) => recent.includes(d.id)) : docs.filter((d) => selected.includes(d.id))
  if (!targets.length) return 'I could not tell which files you mean. Attach a file in this chat first, or name it (for example: move budget.xlsx to folder Finance).'
  const { id, created } = await ensurePath(cmd.path)
  for (const d of targets) {
    if (cmd.action === 'copy') await fetch(`/api/documents/${d.id}/copy`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ folder_id: id }) })
    else await moveDoc(d.id, id)
  }
  window.dispatchEvent(new Event('docs-changed'))
  const where = cmd.path.join(' / ')
  return `${cmd.action === 'copy' ? 'Copied' : 'Moved'} ${targets.map((d) => `**${d.name}**`).join(', ')} ${cmd.action === 'copy' ? 'into' : 'to'} the folder **${where}**${created.length ? ` (created ${created.join(', ')})` : ''}. You can see it under Data sources.`
}
