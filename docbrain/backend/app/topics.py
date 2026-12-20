"""Does a question belong to the user's files and memory, or is it just a conversation?

DocBrain keeps a keyword picture of everything that was added (every word of every file, the file names, the memory notes) in its search index.
A question is checked against that picture in a few milliseconds BEFORE anything is searched or sent to the AI:
 - it names or shows a way to the user's data ("my documents", "in the files", "search my memory"), or
 - it uses words that really occur in the files (two or more everyday-looking words, or one rare word such as a name),
then the files (and the memory notes) are searched. Anything else ("From now on I will call you Moja", "what is the capital of France",
"which languages do you speak") is answered like a general AI assistant, with no search and no memory.
"""
import re

from . import store

# everyday English: these say nothing about the user's files even when a file happens to contain them
COMMON = set("""
able about above across act action actually add after again against age ago agree ahead all allow almost alone along already also always among amount and another answer any anyone anything
anyway appear are area around ask asked at away back bad be because become been before begin behind being believe below best better between big bit both bring build busy but buy by call called
came can cannot care case certain change check choose clear close come coming common complete could course create current cut day days deal decide did different do does doing done down during
each early easy either else end enough even ever every everyone everything exactly example expect fact far fast feel few find fine first follow for form free friend from full further future
game gave general get gets getting give given gives go going gone good got great group grow had half hand happen happens hard has have having he hear heard hello help her here hers hi high him his
hold home hope hour how however hundred i idea if important in include into is it its itself job just keep kind knew know known large last late later learn least leave left less let lets life like
likely line little live long look looking lot made main make makes making man many may maybe me mean means meet might mind mine minute miss more most move much must my myself name near need needs
never new next nice night no nobody none nor not note nothing now number of off often oh ok okay old on once one only open or order other others our out over own part past people perhaps person
place plan play please point possible power present pretty probably problem put question quick quickly quite rather read ready real really reason receive remember repeat reply respond response rest
result return right room run said same saw say saying says see seem seen send sent set several shall she short should show side since small so some someone something sometimes soon sorry speak
start started state still stop story such sure take taken talk tell than thank thanks that the their them then there these they thing things think this those though thought three through time
times to today together told too took top toward try trying turn two under understand until up upon us use used useful using usually very wait want wanted was way we week well went were what
whatever when where whether which while who whole whom whose why will with within without word words work working world would write wrong yes yesterday yet you young your yours yourself
python java javascript code coding program programs script function functions class sql html css api app website database error bug server computer software algorithm array string list loop variable math maths equation formula weather joke poem essay email letter translate translation story recipe news price stock movie song
hey dear mr mrs ms sir madam bro boss friend buddy dude name names nickname called calling calls spoken speaking spoke language languages hindi gujarati marathi english tone voice sound
respond responds responded responding answer answers answered answering reply replies replied replying follow following follows remember remembered forget never always okay sure alright
""".split())
EXPLICIT_DATA = re.compile(
    r"\b(my|the|these|those|our|your|all|uploaded|attached)\s+(documents?|docs?|files?|data|sheets?|spreadsheets?|excel|pdfs?|reports?|recordings?|library|folders?|knowledge base|sources?)\b"
    r"|\b(in|from|across|using|through|according to)\s+(the\s+|my\s+)?(documents?|docs?|files?|data|library|sources?|recordings?)\b"
    r"|\b(search|look|find|check|read|summari[sz]e|analy[sz]e)\b.{0,25}\b(documents?|docs?|files?|data|sources?|recordings?|memory|notes)\b|\bdata\s*sources?\b"
    r"|\b(action items?|key (numbers|dates|points|figures|takeaways)|main process|flow ?diagram|this (file|document|report|sheet|recording|call|conversation|pdf)|the (recordings?|calls?|conversations?|transcripts?)\b)", re.I)
EXPLICIT_MEMORY = re.compile(r"\b(search|check|use|look (in|into|at)|from|in)\s+(your\s+|the\s+|my\s+)?memory\b|\bwhat (did|have) you (learn|learned|remember)\b|\byour (notes|memory)\b|\bearlier answers?\b|\bwhat do you remember\b", re.I)
CHAT = re.compile(
    r"\b(from now on|i (will|am going to|'ll) call you|call you|your name|my name is|i am called|you (have|need|ought) to|you (should|must|can)\b.{0,15}\b(respond|answer|reply|call|speak|talk)|pretend|act as|be my|"
    r"nice to meet|how are you|good (morning|afternoon|evening|night)|thank(s| you)|sorry|talk to me|speak (in|with|to)|answer (me )?in|reply (to me )?in|respond (to me )?in|remember that (i|my)|"
    r"tell me a (joke|story)|who (are|made|created) you|are you (a|an)\b)", re.I)
# words that, in a business setting, mean "the user's own company and data": they point at the files even when no single word is rare
ENTITY = re.compile(r"\b(this|the|that|our|their|your|his|her)\s+(company|firm|organi[sz]ation|business|factory|plant|brand|group|team)\b"
                    r"|\b(employees?|staff|workers?|headcount|turnover|revenue|founder|founders|directors?|ceo|exports?|customers?|clients?|branches|outlets?|stores?|departments?|divisions?|sectors?|products?|manufactur\w*)\b", re.I)
_word = re.compile(r"[a-z][a-z'\-]{2,}")


def _core(w: str) -> str:
    return re.sub(r"(ing|ed|es|s|ly)$", "", w) if len(w) > 4 else w


def _common(w: str) -> bool:
    return w in COMMON or _core(w) in COMMON or w + "e" in COMMON


def _count(c, table: str, w: str) -> int:
    try:
        return c.execute(f"SELECT COUNT(*) FROM {table} WHERE {table} MATCH ?", (f'"{w}"',)).fetchone()[0]
    except Exception:
        return 0


def check(question: str, q_en: str = "", history_query: str = "") -> dict:
    """{"docs": bool, "memory": bool, "terms": [...], "why": str}. Fast: a handful of index look-ups."""
    text = " ".join(t for t in (question, q_en, history_query) if t)
    if CHAT.search(question) and not EXPLICIT_DATA.search(question):
        return {"docs": False, "memory": False, "terms": [], "why": "conversation"}
    explicit_docs, explicit_mem = bool(EXPLICIT_DATA.search(text)), bool(EXPLICIT_MEMORY.search(text))
    words = [w for w in dict.fromkeys(_word.findall(text.lower().replace("’", "'"))) if not _common(w) and w not in store.STOP]
    docs_terms: list[str] = []; mem_terms: list[str] = []; rare = False; central = False
    if words:
        with store.conn() as c:
            names = set().union(*(store._name_words(d["name"]) for d in c.execute("SELECT name FROM docs").fetchall())) if words else set()
            for w in words[:10]:
                n = _count(c, "chunks", w)
                if n or w in names:
                    docs_terms.append(w)
                    if 0 < n <= 3 and len(w) >= 4 or (w in names and len(w) >= 4):
                        rare = True
                    if n >= 6 and len(w) >= 4:
                        central = True                  # a word the files talk about a lot (their main topics): one such word is enough
                if _count(c, "memory_fts", w):
                    mem_terms.append(w)
    related = len(docs_terms) >= 2 or rare or central or bool(ENTITY.search(text))
    return {"docs": explicit_docs or explicit_mem or related, "memory": explicit_mem or len(mem_terms) >= 2, "terms": docs_terms[:6],
            "why": "asked for the files" if explicit_docs else "asked for the memory" if explicit_mem else f"words found in your files: {', '.join(docs_terms[:4]) or 'your company'}" if related else "not about your files"}
