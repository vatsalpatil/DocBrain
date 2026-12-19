import { Bot, Cpu, Mic, Plug, Sparkles, Wrench } from 'lucide-react'
import type { ReactNode } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'

const TILES: [string, string][] = [
  ['4', 'languages: English, Hindi, Gujarati, Marathi'],
  ['1', 'AI call per chat answer'],
  ['0', 'tool calls made by the AI in the chat'],
  ['10', 'tools offered to other AI apps (MCP)'],
  ['9', 'local models: 7 speech, 2 translation'],
  ['0', 'AI calls for dictation and translation'],
]

const SPEECH: [string, string, string, string][] = [
  ['Systran/faster-whisper-base', 'English, Low accuracy', 'Whisper base', '142 MB'],
  ['Systran/faster-whisper-small', 'English, Medium accuracy; the first look at any recording (language probabilities)', 'Whisper small', '464 MB'],
  ['Systran/faster-whisper-large-v3', 'High accuracy for English, Gujarati and Marathi', 'Whisper large-v3', '2.9 GB'],
  ['mobiuslabsgmbh/faster-whisper-large-v3-turbo', 'Marathi on Low and Medium', 'Whisper large-v3 turbo', '1.6 GB'],
  ['ukta-app/whisper-gujarati-ct2', 'Gujarati on every level, and all Gujarati dictation', 'Whisper small, tuned on Gujarati', '241 MB'],
  ['collabora/faster-whisper-small-hindi', 'Hindi on Low accuracy; Hindi dictation', 'Whisper small, tuned on Hindi', '465 MB'],
  ['collabora/faster-whisper-medium-hindi', 'Hindi on Medium and High accuracy', 'Whisper medium, tuned on Hindi', '1.5 GB'],
]
const TRANSLATE: [string, string, string][] = [
  ['OpenNMT/nllb-200-distilled-1.3B-ct2-int8', 'Hindi, Gujarati and Marathi to English, offline. Also used to translate a Hindi or Gujarati chat question for the search.', '1.4 GB'],
  ['JustFrederik/nllb-200-distilled-600M-ct2-int8', 'The same job when the server is short of memory', '618 MB'],
]
const LEVELS: [string, string, string, string, string][] = [
  ['Low', 'base', 'tuned Gujarati', 'tuned small Hindi', 'large-v3 turbo'],
  ['Medium', 'small', 'tuned Gujarati, wider search', 'tuned medium Hindi', 'large-v3 turbo'],
  ['High', 'large-v3', 'large-v3', 'tuned medium Hindi', 'large-v3'],
]
const MCP: [string, string, string][] = [
  ['list_folders', 'The folder tree with the number of files in each.', 'lookup'],
  ['list_documents', 'Files, optionally inside one folder, with type and size.', 'lookup'],
  ['search_documents', 'Full-text search; returns the best matching passages with file names.', 'lookup'],
  ['read_document', 'The whole text of one file (up to 20,000 characters).', 'lookup'],
  ['ask_documents', 'Asks a question and gets a written answer with sources, the same as the chat.', 'AI model'],
  ['document_insights', 'Keywords, table statistics (rows, min, max, mean, sum of numeric columns) and a preview of one file.', 'lookup'],
  ['search_memory', 'What DocBrain learned from earlier answers on a topic.', 'lookup'],
  ['web_search', 'Searches the web (DuckDuckGo, Wikipedia as backup) and reads the top pages.', 'web'],
  ['ingest_file', 'Adds a file from the server\'s disk to the library.', 'parsers, speech models'],
  ['voice_report', 'The tone, emotion and transcript analysis of a recording (can run it if missing).', 'speech models'],
]
const AI_CALLS: [string, string, string][] = [
  ['Chat answer', '1 streamed call', 'System rules, the last 4 messages, matching snippets (at most about 6,000 characters) and your question. If the model fails or is rate limited, the next key or the next model (up to 5) is tried before the first word is shown.'],
  ['Hindi or Gujarati question', '0 calls', 'Translated by the offline NLLB model. The AI is only used if that model cannot run.'],
  ['Greeting or "which languages do you speak?"', '1 call, no search', 'Answered directly from what DocBrain knows about itself.'],
  ['Voice Lab report', '2 calls at most', 'One scores the sentiment of each sentence, one writes the summary and action items. Without a key, or at the daily limit, offline word lists are used.'],
  ['Chat dictation', '0 calls', 'Local speech models only.'],
  ['Memory notes, search, folders, export', '0 calls', 'Done by code.'],
]
const ENGINES: [string, string][] = [
  ['FastAPI + Uvicorn', 'One server for the website, the API and /mcp.'],
  ['SQLite with FTS5', 'Documents, 800-character chunks (100 overlap), memory notes (newest 500), chats (newest 500), activity.'],
  ['pypdf, python-docx, python-pptx, openpyxl, csv, Tesseract OCR', 'Readers for PDF, Word, PowerPoint, Excel, CSV and images.'],
  ['ffmpeg', 'Decodes any audio or video to 16 kHz mono for the speech models.'],
  ['faster-whisper (CTranslate2)', 'Runs the Whisper models on the CPU in a separate worker process.'],
  ['CTranslate2 + SentencePiece', 'Runs the NLLB-200 translation models.'],
  ['OpenRouter', 'The AI models. DocBrain does not host one: the router picks from the catalogue, free models first.'],
  ['DuckDuckGo and Wikipedia', 'Web search, only when you ask. Only the search words leave the server.'],
  ['React, Vite, Tailwind', 'The website.'],
]

function Table({ head, rows, widths }: { head: string[]; rows: ReactNode[][]; widths?: string[] }) {
  return (
    <div className="overflow-x-auto rounded-xl border border-border">
      <table className="w-full min-w-[34rem] text-left text-sm">
        <thead className="bg-muted/50 text-xs uppercase tracking-wide text-muted-foreground"><tr>{head.map((h, i) => <th key={h} className="px-3 py-2 font-medium" style={{ width: widths?.[i] }}>{h}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i} className="border-t border-border align-top">{r.map((c, j) => <td key={j} className={j === 0 ? 'px-3 py-2 font-medium' : 'px-3 py-2 text-muted-foreground'}>{c}</td>)}</tr>)}</tbody>
      </table>
    </div>
  )
}
const code = (t: string) => <code className="rounded bg-muted px-1.5 py-0.5 text-xs text-foreground">{t}</code>

export function Inventory() {
  return (
    <>
      <Card className="glass">
        <CardHeader><CardTitle className="flex items-center gap-2"><Cpu className="size-4 text-accent" />The pipeline in numbers</CardTitle></CardHeader>
        <CardContent className="space-y-3">
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
            {TILES.map(([n, t]) => <div key={t} className="rounded-xl border border-border bg-card/60 p-3"><p className="gradient-text text-2xl font-bold">{n}</p><p className="text-xs text-muted-foreground">{t}</p></div>)}
          </div>
          <p className="text-sm text-muted-foreground">
            <b className="text-foreground">Why no tool calls in the chat?</b> The AI never decides to search or read a file. DocBrain's own code does that first (translate, search, read memory, optionally search the web), hands the result to the AI model once, and the AI writes the answer from it. This is faster, uses far fewer tokens, and the sources shown are exactly what the model was given. Tool calls exist only on the other side: other AI apps (Claude and more) can call DocBrain's ten tools over MCP.
          </p>
        </CardContent>
      </Card>

      <Card className="glass">
        <CardHeader><CardTitle className="flex items-center gap-2"><Bot className="size-4 text-accent" />How the chat decides what to do</CardTitle></CardHeader>
        <CardContent className="space-y-2 text-sm">
          <ol className="grid gap-2 sm:grid-cols-2">
            <li className="rounded-xl border border-border bg-muted/30 p-3"><b>1. About DocBrain or small talk?</b><br /><span className="text-muted-foreground">Greetings, "which languages do you speak", "what can you do", "are you an AI": no search. The AI answers directly (English, Hindi, Gujarati and Marathi, voice and text).</span></li>
            <li className="rounded-xl border border-border bg-muted/30 p-3"><b>2. Does it point at your files?</b><br /><span className="text-muted-foreground">In a few milliseconds the question is checked against DocBrain's keyword picture of your data (every word in the search index, file names and memory notes). Everyday words are ignored; real matches, or asking for "my documents" or "your memory", switch the search on: chunks, analysed voice recordings and memory notes (and web pages if you asked). The AI then answers from these and cites the file names.</span></li>
            <li className="rounded-xl border border-border bg-muted/30 p-3"><b>3. Conversation or a general question?</b><br /><span className="text-muted-foreground">"From now on I will call you Moja", facts, writing, code, maths: no search and no memory at all. The AI answers like any assistant, follows names and instructions you give it, and you can still say "search my documents" or "check your memory" at any time.</span></li>
            <li className="rounded-xl border border-border bg-muted/30 p-3"><b>4. Unclear or misspelled?</b><br /><span className="text-muted-foreground">It says what it understood, answers if the files support it, otherwise asks one short question and offers two or three topics.</span></li>
          </ol>
        </CardContent>
      </Card>

      <Card className="glass">
        <CardHeader><CardTitle className="flex items-center gap-2"><Sparkles className="size-4 text-accent" />Where the AI model is used</CardTitle></CardHeader>
        <CardContent><Table head={['Feature', 'AI model calls', 'What happens']} widths={['22%', '14%', '64%']} rows={AI_CALLS} /></CardContent>
      </Card>

      <Card className="glass">
        <CardHeader><CardTitle className="flex items-center gap-2"><Mic className="size-4 text-accent" />Speech and translation models (run on the server, no key needed)</CardTitle></CardHeader>
        <CardContent className="space-y-4">
          <Table head={['Model', 'Used for', 'What it is', 'Size']} widths={['30%', '38%', '22%', '10%']} rows={SPEECH} />
          <Table head={['Translation model', 'Used for', 'Size']} widths={['34%', '56%', '10%']} rows={TRANSLATE} />
          <div>
            <p className="mb-2 text-sm font-medium">Which speech model each accuracy level uses (Voice Lab)</p>
            <Table head={['Level', 'English', 'Gujarati', 'Hindi', 'Marathi']} rows={LEVELS} />
            <p className="mt-2 text-xs text-muted-foreground">If a model cannot run (not enough memory, a failed download) the next lighter level is used and the report says so. Chat dictation always uses the fast tuned models: Gujarati {code('whisper-gujarati')}, Hindi, Marathi, and Whisper small for English.</p>
          </div>
        </CardContent>
      </Card>

      <Card className="glass">
        <CardHeader><CardTitle className="flex items-center gap-2"><Plug className="size-4 text-accent" />Tools other AI apps can call (MCP): 10</CardTitle></CardHeader>
        <CardContent><Table head={['Tool', 'What it does', 'Uses']} widths={['22%', '62%', '16%']} rows={MCP.map(([a, b, c]) => [code(a), b, c])} /></CardContent>
      </Card>

      <Card className="glass">
        <CardHeader><CardTitle className="flex items-center gap-2"><Wrench className="size-4 text-accent" />Engines and libraries</CardTitle></CardHeader>
        <CardContent><Table head={['Part', 'Role']} widths={['38%', '62%']} rows={ENGINES} /></CardContent>
      </Card>
    </>
  )
}
