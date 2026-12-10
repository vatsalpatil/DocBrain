/** Theme / font / size preferences. Stored in this browser (localStorage) and applied to <html> instantly. */
import './fonts'

export type Theme = { id: string; name: string; mode: 'dark' | 'light'; bg: string; fg: string; card: string; muted: string; mfg: string; border: string; primary: string; accent: string }
export const DARK_THEMES: Theme[] = [
  { id: 'midnight', name: 'Midnight', mode: 'dark', bg: '#0a0a14', fg: '#e8e8f2', card: '#12121f', muted: '#1b1b2e', mfg: '#8e8eab', border: '#27273f', primary: '#7c6cf6', accent: '#22d3ee' },
  { id: 'ocean', name: 'Ocean', mode: 'dark', bg: '#06141f', fg: '#e3f1fa', card: '#0c2233', muted: '#12304a', mfg: '#8fb0c7', border: '#1c4263', primary: '#1d8fe0', accent: '#2dd4bf' },
  { id: 'forest', name: 'Forest', mode: 'dark', bg: '#08140e', fg: '#e6f2ea', card: '#0f2217', muted: '#17301f', mfg: '#8cae98', border: '#24432f', primary: '#22a35a', accent: '#a3e635' },
  { id: 'sunset', name: 'Sunset', mode: 'dark', bg: '#170b10', fg: '#f8e9ec', card: '#231218', muted: '#331a23', mfg: '#b9909b', border: '#4a2430', primary: '#e8546b', accent: '#fb923c' },
  { id: 'graphite', name: 'Graphite', mode: 'dark', bg: '#111113', fg: '#ececee', card: '#1a1a1d', muted: '#26262a', mfg: '#9a9aa3', border: '#34343a', primary: '#5b8def', accent: '#94a3b8' },
  { id: 'nord', name: 'Nord', mode: 'dark', bg: '#2e3440', fg: '#eceff4', card: '#3b4252', muted: '#434c5e', mfg: '#a3adc2', border: '#4c566a', primary: '#5e81ac', accent: '#88c0d0' },
  { id: 'dracula', name: 'Dracula', mode: 'dark', bg: '#1e1f29', fg: '#f8f8f2', card: '#282a36', muted: '#343746', mfg: '#a0a4c0', border: '#44475a', primary: '#7c5cf0', accent: '#ff79c6' },
  { id: 'coffee', name: 'Coffee', mode: 'dark', bg: '#17110d', fg: '#f1e7dd', card: '#221a14', muted: '#31251d', mfg: '#b3a090', border: '#45352a', primary: '#b5651d', accent: '#e0b070' },
  { id: 'crimson', name: 'Crimson', mode: 'dark', bg: '#140808', fg: '#f6e8e8', card: '#200f0f', muted: '#301717', mfg: '#b89494', border: '#442020', primary: '#d62839', accent: '#ff9f1c' },
  { id: 'contrast', name: 'High contrast', mode: 'dark', bg: '#000000', fg: '#ffffff', card: '#0a0a0a', muted: '#1a1a1a', mfg: '#d0d0d0', border: '#8a8a8a', primary: '#3b82f6', accent: '#ffd400' },
]
export const LIGHT_THEMES: Theme[] = [
  { id: 'lavender', name: 'Lavender', mode: 'light', bg: '#f6f6fb', fg: '#1a1a2e', card: '#ffffff', muted: '#ececf6', mfg: '#5d5d7a', border: '#d9d9ea', primary: '#6556e6', accent: '#0e7490' },
  { id: 'snow', name: 'Snow', mode: 'light', bg: '#fafafa', fg: '#18181b', card: '#ffffff', muted: '#f0f0f2', mfg: '#606068', border: '#dcdce0', primary: '#2563eb', accent: '#0d9488' },
  { id: 'sky', name: 'Sky', mode: 'light', bg: '#f0f7ff', fg: '#0f2236', card: '#ffffff', muted: '#e1eefc', mfg: '#4f6a85', border: '#c6dcf2', primary: '#1d6fd1', accent: '#0891b2' },
  { id: 'mint', name: 'Mint', mode: 'light', bg: '#f0faf5', fg: '#10291d', card: '#ffffff', muted: '#e0f3ea', mfg: '#4a6b58', border: '#c3e4d2', primary: '#15803d', accent: '#0d9488' },
  { id: 'peach', name: 'Peach', mode: 'light', bg: '#fff5f0', fg: '#2d1810', card: '#ffffff', muted: '#ffe8de', mfg: '#7a5646', border: '#f4d3c4', primary: '#d9531e', accent: '#b45309' },
  { id: 'sand', name: 'Sand', mode: 'light', bg: '#faf6ec', fg: '#2b2412', card: '#fffdf7', muted: '#f1ead6', mfg: '#6e6446', border: '#e2d8bb', primary: '#a16207', accent: '#0f766e' },
  { id: 'rose', name: 'Rose', mode: 'light', bg: '#fff1f4', fg: '#2d0f1a', card: '#ffffff', muted: '#ffe0e8', mfg: '#80505e', border: '#f4c6d2', primary: '#d6336c', accent: '#7c3aed' },
  { id: 'lilac', name: 'Lilac', mode: 'light', bg: '#f7f3ff', fg: '#22123d', card: '#ffffff', muted: '#ebe3fb', mfg: '#66558a', border: '#d8cbf3', primary: '#7c3aed', accent: '#db2777' },
  { id: 'slate', name: 'Slate', mode: 'light', bg: '#f1f5f9', fg: '#0f172a', card: '#ffffff', muted: '#e2e8f0', mfg: '#52607a', border: '#cbd5e1', primary: '#334155', accent: '#0284c7' },
  { id: 'paper', name: 'Paper', mode: 'light', bg: '#f5efe3', fg: '#2a2118', card: '#fbf7ee', muted: '#ebe2cf', mfg: '#75664f', border: '#dacfb5', primary: '#8a5a2b', accent: '#2f6f5e' },
]
export const THEMES = [...DARK_THEMES, ...LIGHT_THEMES]

export const FONTS = [
  { id: 'system', name: 'System', stack: 'ui-sans-serif, system-ui, "Segoe UI", Roboto, Helvetica, Arial, sans-serif' },
  { id: 'inter', name: 'Inter', stack: '"Inter", system-ui, sans-serif' },
  { id: 'poppins', name: 'Poppins', stack: '"Poppins", system-ui, sans-serif' },
  { id: 'nunito', name: 'Nunito', stack: '"Nunito", system-ui, sans-serif' },
  { id: 'lato', name: 'Lato', stack: '"Lato", system-ui, sans-serif' },
  { id: 'montserrat', name: 'Montserrat', stack: '"Montserrat", system-ui, sans-serif' },
  { id: 'source-sans-3', name: 'Source Sans 3', stack: '"Source Sans 3", system-ui, sans-serif' },
  { id: 'merriweather', name: 'Merriweather', stack: '"Merriweather", Georgia, serif' },
  { id: 'jetbrains-mono', name: 'JetBrains Mono', stack: '"JetBrains Mono", ui-monospace, Consolas, monospace' },
  { id: 'atkinson-hyperlegible', name: 'Atkinson Hyperlegible', stack: '"Atkinson Hyperlegible", system-ui, sans-serif' },
]
export const SIZES = [{ id: 'sm', name: 'Small', px: 14 }, { id: 'md', name: 'Medium', px: 16 }, { id: 'lg', name: 'Large', px: 18 }, { id: 'xl', name: 'Extra large', px: 20 }]

export type Appearance = { theme: string; font: string; size: string }
const KEY = 'appearance'
const DEFAULT: Appearance = { theme: 'midnight', font: 'system', size: 'md' }

export function loadAppearance(): Appearance {
  try {
    const a = { ...DEFAULT, ...JSON.parse(localStorage.getItem(KEY) || '{}') }
    return { theme: THEMES.some((t) => t.id === a.theme) ? a.theme : DEFAULT.theme, font: FONTS.some((f) => f.id === a.font) ? a.font : DEFAULT.font, size: SIZES.some((s) => s.id === a.size) ? a.size : DEFAULT.size }
  } catch { return DEFAULT }
}

const lum = (h: string) => {
  const c = [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4))
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
}
/** Text colour (white or near-black) that reads best on the given background. */
const onColor = (bg: string) => ((1.05 / (lum(bg) + 0.05)) >= ((lum(bg) + 0.05) / 0.06) ? '#ffffff' : '#0b0b12')
const rgb = (h: string) => `${parseInt(h.slice(1, 3), 16)} ${parseInt(h.slice(3, 5), 16)} ${parseInt(h.slice(5, 7), 16)}`

export function applyAppearance(a: Appearance) {
  const t = THEMES.find((x) => x.id === a.theme) ?? THEMES[0]
  const f = FONTS.find((x) => x.id === a.font) ?? FONTS[0]
  const s = SIZES.find((x) => x.id === a.size) ?? SIZES[1]
  const r = document.documentElement
  const vars: Record<string, string> = {
    '--color-background': t.bg, '--color-foreground': t.fg, '--color-card': t.card, '--color-muted': t.muted,
    '--color-muted-foreground': t.mfg, '--color-border': t.border, '--color-primary': t.primary, '--color-accent': t.accent,
    '--glow1': rgb(t.primary), '--glow2': rgb(t.accent), '--glass': rgb(t.card), '--pre': t.mode === 'light' ? t.muted : t.bg, '--strong': t.fg, '--on-primary': onColor(t.primary), '--color-primary-foreground': onColor(t.primary), '--app-font': f.stack,
  }
  for (const [k, v] of Object.entries(vars)) r.style.setProperty(k, v)
  r.dataset.theme = t.id; r.dataset.mode = t.mode; r.style.colorScheme = t.mode
  r.style.fontSize = `${s.px}px`
  localStorage.setItem(KEY, JSON.stringify(a))
  window.dispatchEvent(new Event('appearance-changed'))
}
