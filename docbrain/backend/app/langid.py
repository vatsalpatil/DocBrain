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
EN = set("the a an is are was were be been am i you he she it we they my your our their this that these those what which who whom how many much when where why do does did can could will would should of in on at to for from with about and or but not no yes please tell me give show summarize company employees work works documents document data file files language languages understand speak".split())
_WORD_EN = re.compile(r"[A-Za-z']+")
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


def hits_en(text: str) -> float:
    t = [w.lower() for w in _WORD_EN.findall(text)]
    return sum(1 for w in t if w in EN) / max(1, len(t)) if len(t) >= 2 else 0.0


# Gujarati words as the Hindi model spells them in Devanagari when it is fed Gujarati speech (it writes what it hears, in its own letters)
GU_IN_DEVA = set("छे छो छु छुं छीए छीये नथी मारो मारा मारी मने तने तमे तमें केवू केवी केवु हजी सुधी करीने आपो आपु कीधो कर्यु शुं शू शु मळ्यो मळी तारो तारा".split())
# Hindi words as the Gujarati model spells them in Gujarati letters when it is fed Hindi speech
HI_IN_GU = set("હૈ હૈં મેરા મેરી મુઝે નહીં નહિ કૈસા કૌન ક્યા આપ કરતે હૂં હૂँ કા કી થા થી".split())


def decide(probs: dict, gu_text: str, hi_text: str, en_text: str = "") -> tuple[str, dict]:
    """Which of gu, hi, mr, en is spoken?
    probs: Whisper's probabilities restricted to those four; gu_text / hi_text / en_text: what the Gujarati, the Hindi and the English model wrote for the start of the recording.
    Whisper alone cannot tell short Gujarati, Hindi and Marathi apart (it calls Gujarati "Hindi" with 90 % certainty), so the words each specialist model writes decide:
    Gujarati speech gives fluent Gujarati from the Gujarati model and Gujarati words even in the Hindi model's letters; Hindi speech gives fluent Hindi and Hindi words in the Gujarati model's letters."""
    ev_gu = hits(gu_text, GU) + hits(hi_text, GU_IN_DEVA) - hits(gu_text, HI_IN_GU)
    # English: Whisper gives it a real share AND the English model writes real English AND the Gujarati model does not find fluent Gujarati.
    # (Forcing English on Gujarati speech that contains English words like "data summarize" also gives clean English, because it translates: the Gujarati words decide.)
    if probs.get("en", 0) >= 0.03 and hits_en(en_text) >= 0.4 and ev_gu < 0.15:
        return "en", {"en": 1.0, "margin": 1.0, "runner_up": "hi"}
    ev_hi = hits(hi_text, HI) - hits(hi_text, GU_IN_DEVA) + hits(gu_text, HI_IN_GU)
    ev_mr = hits(hi_text, MR)                      # Marathi words in the Hindi model's Devanagari output
    mr_marks = hits(hi_text, MR_ONLY) - hits(hi_text, HI_ONLY)
    # Whisper's own opinion is floored: it can nudge the result but never overrule the words
    L = lambda k: 0.25 * math.log(max(probs.get(k, 0), 0.05))
    score = {
        "gu": 3.0 * ev_gu + L("gu"),          # the Gujarati model is the one that writes fluent Gujarati only when Gujarati is spoken: its words count double
        "hi": 1.5 * ev_hi + L("hi") - 1.5 * max(0.0, ev_mr - ev_hi * 0.5) - 1.5 * max(0.0, mr_marks),
        "mr": 1.5 * ev_mr + 1.5 * max(0.0, mr_marks) + L("mr"),
    }
    ranked = sorted(score, key=score.get, reverse=True)
    best = ranked[0]
    info = {k: round(v, 3) for k, v in score.items()} | {"ev_gu": round(ev_gu, 2), "ev_hi": round(ev_hi, 2), "ev_mr": round(ev_mr, 2),
                                                          "margin": round(score[best] - score[ranked[1]], 3), "runner_up": ranked[1]}
    return best, info
