"""Text-based language check for Gujarati, Hindi and Marathi (and English).

Whisper's own language detection confuses these three (they sound alike and share many words), and short Gujarati-English or Hindi-English mixed sentences are worse.
Better evidence comes from what a language-specific speech model actually writes: real Gujarati speech, written by the Gujarati model, is full of common Gujarati words;
the Hindi model's output on Hindi speech is full of common Hindi words, and so on. This module scores a transcript against short lists of very common words
(function words, pronouns, verb endings) of each language and combines that with Whisper's own probabilities.
"""
import math
import re

GU = set("છે છું છો છીએ હતો હતી હતા હતું અને ના ની નો નું નાં માં માટે થી થી પર ને કે કોણ ક્યારે શું કેવી કેવો કેવું આ તે એ એક પણ કરે કરો કરીને કરવા કરી કર્યું થયું થઈ થાય નથી નહીં મને તમને તમે હું અમે આપણે આપો આપ્યા આવ્યા આવે જાય જઈશું બતાવો બતાવીશું કેટલો કેટલી કેટલું આજે કાલે જ તો પછી જે જેમ તેમ વધુ ખૂબ સૌથી સાથે વિશે અથવા બધા દરેક કોઈ તેઓ તેના તેની તેનું તેમની પેલા".split())
HI = set("है हैं था थी थे हो होता होती होते और से में पर को ने का की के कि यह वह इस उस एक भी तो ही कर करके करना करता करती करते किया गया गई गए रहा रही रहे मैं मुझे हम आप तुम तुम्हें हमें दो दीजिए देना कुछ कोई सब लेकिन क्योंकि अगर जब तब कब कहाँ क्या कौन कैसे कितना कितनी बहुत बात आज कल यहाँ वहाँ साथ लिए वाला वाली वाले चल रहा".split())
MR = set("आहे आहेत होता होती होते आणि किंवा काय कधी कोण कसे कुठे हे ते या त्या मी तू तुम्ही आम्ही आपण केले केली केला झाले झाली झाला मध्ये साठी पासून वर ला चा ची चे चं ना नाही मला तुला त्याला तिला द्या दे करून करा करणे सांगितले म्हणून पण फक्त खूप सर्व काही आज उद्या कालच".split())
# words spelled differently in Marathi and Hindi (strong separators for the shared Devanagari script)
MR_ONLY = set("आहे आहेत आणि मी मला तुम्ही आम्ही केले झाले नाही द्या करून सांगितले म्हणून फक्त खूप उद्या".split())
HI_ONLY = set("है हैं और मैं मुझे हम तुम्हें करके कर्ता किया गया रहा रही क्या कौन कैसे बहुत लेकिन क्योंकि लिए चल दो".split())
_WORD = re.compile(r"[\u0900-\u097f\u0a80-\u0aff]+")


def _tokens(text: str) -> list[str]:
    return _WORD.findall(text)


def hits(text: str, words: set[str]) -> float:
    t = _tokens(text)
    return sum(1 for w in t if w in words) / max(1, len(t))


def script_share(text: str) -> dict:
    letters = [c for c in text if c.isalpha()]
    n = max(1, len(letters))
    return {"deva": sum("\u0900" <= c <= "\u097f" for c in letters) / n, "guj": sum("\u0a80" <= c <= "\u0aff" for c in letters) / n}


def decide(probs: dict, gu_text: str, hi_text: str) -> tuple[str, dict]:
    """Which of gu, hi, mr, en is spoken?
    probs: Whisper's probabilities restricted to those four; gu_text / hi_text: what the Gujarati and the Hindi model wrote for the start of the recording."""
    ev_gu = hits(gu_text, GU)
    ev_hi = hits(hi_text, HI)
    ev_mr = hits(hi_text, MR)                      # Marathi words in the Hindi model's Devanagari output
    mr_marks = hits(hi_text, MR_ONLY) - hits(hi_text, HI_ONLY)
    L = lambda k: 0.25 * math.log(max(probs.get(k, 0), 1e-3))          # Whisper's own opinion counts a little; the words count more (weights tuned on 51 clips)
    score = {
        "gu": 1.5 * ev_gu + L("gu"),
        "hi": 1.5 * ev_hi + L("hi") - 1.5 * max(0.0, ev_mr - ev_hi * 0.5) - 1.5 * max(0.0, mr_marks),
        "mr": 1.5 * ev_mr + 1.5 * max(0.0, mr_marks) + L("mr"),
    }
    ranked = sorted(score, key=score.get, reverse=True)
    best = ranked[0]
    info = {k: round(v, 3) for k, v in score.items()} | {"ev_gu": round(ev_gu, 2), "ev_hi": round(ev_hi, 2), "ev_mr": round(ev_mr, 2),
                                                          "margin": round(score[best] - score[ranked[1]], 3), "runner_up": ranked[1]}
    return best, info
