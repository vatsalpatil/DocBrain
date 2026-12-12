"""English words inside Gujarati / Hindi / Marathi speech.

People often mix English words into their language ("Mane data summarize karine aapo", "kaale meeting ma stock report batavishu"). A speech model for Gujarati writes those English words
as they sound in Gujarati letters (ડેટા, સમરાઇઝ, મીટીંગ, રિપોર્ટ) and often spells them badly (દેતા, સમ્રાઇઝ), and a translator then reads the badly spelled word literally
("data summarize" became "the debtor by emperor"). This module recognises such words by their sound and puts the English word back before translating.

How: turn the native word into a rough sound skeleton (consonants only, similar sounds merged) and compare it with the skeleton of a list of English words people commonly use
in business and daily talk. A match needs at least three consonants (so ordinary short Gujarati words are never touched), or a listed spelling for very short words like "data".
"""
import re

# Devanagari and Gujarati consonants -> sound class
_C = {}
for _dev, _guj, _cls in (("कख", "કખ", "K"), ("गघ", "ગઘ", "K"), ("चछ", "ચછ", "C"), ("जझ", "જઝ", "J"), ("टठडढ", "ટઠડઢ", "T"), ("तथदध", "તથદધ", "T"), ("णन", "ણન", "N"),
                        ("पफब भ", "પફબ ભ", "P"), ("म", "મ", "M"), ("य", "ય", ""), ("र", "ર", "R"), ("ल ळ", "લ ળ", "L"), ("व", "વ", "V"), ("शषस", "શષસ", "S"), ("ह", "હ", "")):
    for a, b in zip(_dev.replace(" ", ""), _guj.replace(" ", "")):
        _C[a] = _cls; _C[b] = _cls
_C.update({"ज़": "S", "ફ": "P", "फ़": "P", "ઝ": "S", "झ": "J"})
_Z = {"ઝ": "S", "ज़": "S"}
_MARKS = set("\u093c\u094d\u0902\u0901\u0903\u0acd\u0a82\u0a81\u0a83")          # nukta, virama, anusvara...
_SKIP = re.compile(r"[\u0900-\u097f\u0a80-\u0aff]")


def native_key(word: str) -> str:
    out = []
    for ch in word:
        c = _Z.get(ch) or _C.get(ch)
        if c and (not out or out[-1] != c):
            out.append(c)
    return "".join(out)


_LAT = {"b": "P", "p": "P", "f": "P", "v": "V", "w": "V", "t": "T", "d": "T", "k": "K", "g": "K", "q": "K", "c": "K", "x": "KS", "j": "J", "z": "S", "s": "S", "m": "M", "n": "N", "r": "R", "l": "L", "y": "", "h": ""}


def latin_key(word: str) -> str:
    w = word.lower().replace("ph", "f").replace("sh", "s").replace("ch", "C").replace("th", "t").replace("ck", "k").replace("tion", "sn").replace("ce", "se").replace("ci", "si").replace("cy", "sy")
    out = []
    for ch in w:
        c = "C" if ch == "C" else _LAT.get(ch, "")
        for x in c:
            if not out or out[-1] != x:
                out.append(x)
    return "".join(out)


VOCAB = """data summarize summary report meeting stock rate diamond parcel certificate clarity colour color rough carat order payment invoice mail email file document sample quality price cost
margin profit sales customer supplier delivery shipment bill call message whatsapp update status check list analysis chart graph table download upload send share import export tax cash bank account online
app software system computer mobile phone number address time office manager owner staff worker salary leave holiday today tomorrow yesterday confirm cancel approve reject schedule plan target budget
discount offer deal contract agreement video audio photo image screen password login user admin internet website link page button click open close save delete copy paste print scan form sheet excel pdf
word slide presentation project client team group market product service brand design model type size weight shape cut polish grade lab sorting packet lot piece set box bag courier tracking
doctor hospital school college exam result marks fees train bus flight ticket hotel room booking card debit credit loan interest insurance policy""".split()
_VK: dict[str, str] = {}
for _w in VOCAB:
    _k = latin_key(_w)
    if len(_k) >= 3 and _k not in _VK:
        _VK[_k] = _w
# very short English words are only restored from these spellings (their skeletons are too short to match safely)
ALIASES = {"data": "ડેટા દેતા ડેતા ડેટા ડાટા डेटा देटा देता डाटा", "mail": "મેલ મેઈલ मेल", "file": "ફાઇલ ફાઈલ फाइल", "bill": "બિલ बिल", "call": "કોલ कॉल कॉल", "app": "એપ એપ્લિકેશન ऐप",
           "time": "ટાઇમ ટાઈમ टाइम", "meeting": "મીટીંગ મિટિંગ મીટિંગ મિટીંગ मीटिंग मिटिंग मीटींग", "stock": "સ્ટોક स्टॉक स्टोक", "order": "ઓર્ડર ऑर्डर आर्डर", "list": "લિસ્ટ लिस्ट", "rate": "રેટ रेट", "polished": "પોલિશ્ડ પોલીશ્ડ पॉलिश्ड पोलिश्ड", "lab": "લેબ लैब", "lot": "લોટ लॉट", "bank": "બેંક બેન્ક बैंक", "card": "કાર્ડ कार्ड", "box": "બોક્સ बॉक्स"}
_AL = {a: eng for eng, forms in ALIASES.items() for a in forms.split()}


_SUFFIX = sorted("નો ના ની નું નાં માં માટે થી ને ની ए ए का की के को से में पर च्या ला चा ची चे मध्ये साठी वर ાં ો ે ી ું".split(), key=len, reverse=True)
_NOT_LOAN = set("પોલીસ पुलिस पोलीस".split())            # Gujarati / Hindi / Marathi words that merely sound like an English word on the list


def _lookup(core: str) -> str | None:
    eng = _AL.get(core)
    if eng is None and len(core) >= 3:
        k = native_key(core)
        if len(k) >= 3:
            eng = _VK.get(k)
    return eng


def restore(text: str, native_words: set[str] | None = None) -> tuple[str, int]:
    """Returns the text with recognised English loanwords put back in Latin letters, and how many were restored."""
    n = 0
    out = []
    for tok in re.split(r"(\s+)", text):
        core = re.sub(r"[^\u0900-\u097f\u0a80-\u0aff]", "", tok)
        if not core or (native_words and core in native_words):
            out.append(tok); continue
        if core in _NOT_LOAN:
            out.append(tok); continue
        eng = _lookup(core)
        tail = ""
        if eng is None:                                  # the word may carry a postposition: મીટીંગમાં = meeting + ma
            for suf in _SUFFIX:
                if core.endswith(suf) and len(core) - len(suf) >= 2:
                    base = core[: -len(suf)]
                    eng = _lookup(base)
                    if eng:
                        tail = suf; core = base; break
        if eng:
            out.append(tok.replace(core + tail, eng + " " + tail) if tail else tok.replace(core, eng)); n += 1
        else:
            out.append(tok)
    return "".join(out), n
