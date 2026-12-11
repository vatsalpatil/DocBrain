import { Square, Volume2 } from 'lucide-react'
import { useEffect, useState } from 'react'

/** Reads an answer aloud with the browser's own voices (free, nothing is sent anywhere). The language follows the answer: Hindi, Gujarati or English. */
const plain = (t: string) => t.replace(/```[\s\S]*?```/g, ' ').replace(/\[[^\]]+\.[a-z0-9]{2,5}\]/gi, '').replace(/[*_`#>|]/g, ' ').replace(/\s+/g, ' ').trim()
const langOf = (t: string) => (/[\u0A80-\u0AFF]/.test(t) ? 'gu' : /[\u0900-\u097F]/.test(t) ? 'hi' : 'en')
const TAG: Record<string, string> = { gu: 'gu-IN', hi: 'hi-IN', en: 'en' }
const NAME: Record<string, string> = { gu: 'Gujarati', hi: 'Hindi', en: 'English' }

export function ListenButton({ text }: { text: string }) {
  const [on, setOn] = useState(false)
  const [voices, setVoices] = useState(() => (typeof speechSynthesis === 'undefined' ? [] : speechSynthesis.getVoices()))
  useEffect(() => {
    if (typeof speechSynthesis === 'undefined') return
    const f = () => setVoices(speechSynthesis.getVoices()); speechSynthesis.addEventListener('voiceschanged', f)
    return () => { speechSynthesis.removeEventListener('voiceschanged', f); if (on) speechSynthesis.cancel() }
  }, [on])
  if (typeof speechSynthesis === 'undefined') return null
  const clean = plain(text); const lang = langOf(clean)
  const voice = voices.find((v) => v.lang.toLowerCase().startsWith(TAG[lang].toLowerCase())) ?? (lang === 'hi' ? voices.find((v) => v.lang.toLowerCase().startsWith('mr')) : undefined) // Devanagari can be Hindi or Marathi
  const missing = lang !== 'en' && !voices.length ? false : lang !== 'en' && !voice
  function toggle() {
    if (on) { speechSynthesis.cancel(); setOn(false); return }
    const u = new SpeechSynthesisUtterance(clean.slice(0, 3000)); u.lang = voice?.lang || TAG[lang]; if (voice) u.voice = voice
    u.onend = u.onerror = () => setOn(false)
    speechSynthesis.cancel(); speechSynthesis.speak(u); setOn(true)
  }
  return (
    <button type="button" onClick={toggle} disabled={missing} aria-label={on ? 'Stop reading' : 'Read the answer aloud'}
      title={missing ? `This browser has no ${NAME[lang]} voice installed` : on ? 'Stop' : `Listen (${NAME[lang]})`}
      className="flex items-center gap-1 rounded-md px-1.5 py-1 text-xs text-muted-foreground hover:bg-muted hover:text-foreground disabled:opacity-40">
      {on ? <Square className="size-3.5 fill-current" /> : <Volume2 className="size-3.5" />}{on ? 'Stop' : 'Listen'}
    </button>
  )
}
