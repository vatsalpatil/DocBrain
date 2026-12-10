/** Which download formats (if any) the user's question asks for. null = the question is not asking for a file. */
const FORMATS: [string, RegExp][] = [
  ['pdf', /\bpdf\b/i],
  ['docx', /\b(?:docx?|word)\b/i],
  ['pptx', /\b(?:pptx?|powerpoint|slides?|slide deck|deck)\b/i],
  ['xlsx', /\b(?:xlsx?|excel|spreadsheet)\b/i],
  ['csv', /\bcsv\b/i],
  ['md', /\b(?:markdown|md)\b/i],
  ['txt', /\b(?:txt|text file|plain text)\b/i],
  ['html', /\bhtml\b/i],
]
const ASKS = /\b(?:export|download|save|generate|create|make|give|convert|prepare|produce|turn|send|get)\b|\b(?:as|in|into|to)\s+(?:an?\s+)?(?:pdf|docx?|word|pptx?|powerpoint|xlsx?|excel|csv|markdown|txt|html|spreadsheet|slides?)\b/i
const GENERIC = /\b(?:export|download)\b|\b(?:as|into|in)\s+(?:an?\s+)?(?:file|report|document)\b/i

export function wantedFormats(question: string): string[] | null {
  const hit = FORMATS.filter(([, re]) => re.test(question)).map(([f]) => f)
  if (hit.length && ASKS.test(question)) return hit
  if (GENERIC.test(question) || (ASKS.test(question) && /\b(?:report|document|summary|brief)\s+file\b|\ba\s+file\b/i.test(question))) return ['docx', 'pdf', 'xlsx', 'md']
  return null
}
