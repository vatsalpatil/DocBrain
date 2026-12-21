"""Text-based language check for Gujarati, Hindi and Marathi (and English).

Whisper's own language detection confuses these three (they sound alike and share many words), and short Gujarati-English or Hindi-English mixed sentences are worse.
Better evidence comes from what a language-specific speech model actually writes: real Gujarati speech, written by the Gujarati model, is full of common Gujarati words;
the Hindi model's output on Hindi speech is full of common Hindi words, and so on. This module scores a transcript against short lists of very common words
(function words, pronouns, verb endings) of each language and combines that with Whisper's own probabilities.
"""
import math
import re

GU = set("કઈ કયા કયું કેમ શકો શકે શકું આવડે આવડતી જોઈએ કંઈ કાંઈ થયો થયા થઈ તમારે મારે અમારે કરશો કરીશ છીએ હોય શું ક્યારે કેવું કેવી કેવો કેટલું કોને શા મારો મારા મારી મારું તમારો તમારા તમારી તમારું અમારો અમારા અમારી ગયું ગયા ગઈ ઘણો ઘણા ઘણી ખૂબ સરસ સારું સારી સારો કૃપા કરીને આભાર નમસ્તે મળી મળ્યો મળ્યું હજી સુધી ક્યાં કેટલા કેટલી ક્યારે વિશે માહિતી જોઈએ બધા અહીં ત્યાં હમણાં મને તમને છે છું છો છીએ હતો હતી હતા હતું અને ના ની નો નું નાં માં માટે થી થી પર ને કે કોણ ક્યારે શું કેવી કેવો કેવું આ તે એ એક પણ કરે કરો કરીને કરવા કરી કર્યું થયું થઈ થાય નથી નહીં મને તમને તમે હું અમે આપણે આપો આપ્યા આવ્યા આવે જાય જઈશું બતાવો બતાવીશું કેટલો કેટલી કેટલું આજે કાલે જ તો પછી જે જેમ તેમ વધુ ખૂબ સૌથી સાથે વિશે અથવા બધા દરેક કોઈ તેઓ તેના તેની તેનું તેમની પેલા".split())
HI = set("मेरा मेरी मेरे नहीं अभी तक मिला मिली कितने कितनी कैसा कैसी कैसे आपको आपका आपकी हमारा हमारी तुम्हारा उनका उनकी इसका इसकी करें करो दीजिए दीजिये बताइए बताओ चाहिए चाहता चाहती सकते सकता सकती जाता जाती जाते है हैं था थी थे हो होता होती होते और से में पर को ने का की के कि यह वह इस उस एक भी तो ही कर करके करना करता करती करते किया गया गई गए रहा रही रहे मैं मुझे हम आप तुम तुम्हें हमें दो दीजिए देना कुछ कोई सब लेकिन क्योंकि अगर जब तब कब कहाँ क्या कौन कैसे कितना कितनी बहुत बात आज कल यहाँ वहाँ साथ लिए वाला वाली वाले चल रहा".split())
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


def hits_gu(text: str) -> float:
    """Share of the words that are common Gujarati words or carry a Gujarati ending, minus Hindi words written in Gujarati letters."""
    t = _tokens(text)
    n = sum(1 for w in t if w in GU or (len(w) >= 5 and w.endswith(GU_SUFFIX)))
    bad = sum(1 for w in t if w in HI_IN_GU)
    return (n - bad) / max(1, len(t))


def hits_en(text: str) -> float:
    t = [w.lower() for w in _WORD_EN.findall(text)]
    return sum(1 for w in t if w in EN) / max(1, len(t)) if len(t) >= 2 else 0.0


# Gujarati words as the Hindi model spells them in Devanagari when it is fed Gujarati speech (it writes what it hears, in its own letters)
GU_IN_DEVA = set("छे छो छु छुं छीए छीये नथी मारो मारा मारी मने तने तमे तमें केवू केवी केवु हजी सुधी करीने आपो आपु कीधो कर्यु शुं शू शु मळ्यो मळी तारो तारा".split())
# Hindi words as the Gujarati model spells them in Gujarati letters when it is fed Hindi speech
HI_IN_GU = set("હૈ હૈં મૈં મૈ મેં મેરા મેરી મુઝે કૈસા કૌન ક્યા આપ કરતે કરતા રહા રહી હૂં થા થે દો ઔર લેકિન કિતને કિતની યહ યે વો સે કુછ બહુત હમ તુમ ક્યોં કબ કહાં બડી બડા".split())
GU_SUFFIX = ("માં", "નું")                    # endings only Gujarati words carry (કંપનીમાં, મારો, તમારી, તમારું)


def decide(probs: dict, gu_text: str, hi_text: str, en_text: str = "") -> tuple[str, dict]:
    """Which of gu, hi, mr, en is spoken?
    probs: Whisper's probabilities restricted to those four; gu_text / hi_text / en_text: what the Gujarati, the Hindi and the English model wrote for the start of the recording.
    Whisper alone cannot tell short Gujarati, Hindi and Marathi apart (it calls Gujarati "Hindi" with 90 % certainty), so the words each specialist model writes decide:
    Gujarati speech gives fluent Gujarati from the Gujarati model and Gujarati words even in the Hindi model's letters; Hindi speech gives fluent Hindi and Hindi words in the Gujarati model's letters."""
    ev_gu = hits_gu(gu_text) + hits(hi_text, GU_IN_DEVA)
    # English: Whisper gives it a real share AND the English model writes real English AND the Gujarati model does not find fluent Gujarati.
    # (Forcing English on Gujarati speech that contains English words like "data summarize" also gives clean English, because it translates: the Gujarati words decide.)
    ev_hi_words = hits(hi_text, HI)                 # real Hindi words in the Hindi model's text: forcing English on Hindi speech gives a clean English TRANSLATION, so English must not win then
    if ev_hi_words < 0.2 and ((probs.get("en", 0) >= 0.3 and hits_en(en_text) >= 0.5 and ev_gu < 0.4) or (probs.get("en", 0) >= 0.03 and hits_en(en_text) >= 0.4 and ev_gu < 0.15)):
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


MR_WORDS_GU = {"મી", "મલા", "આહે", "આહેત", "તુમ્હી", "આણિ", "આણી", "આમ્હી", "નાહી", "મધ્યે", "સાઠી"}    # the same Marathi little words as the Gujarati model spells them


def marathi_votes(texts: dict) -> int:
    """How many of the attempts contain a Marathi-only little word (मी, आहे, आणि, तुम्ही...)? Hindi and Gujarati do not use these, but every model that listens to Marathi
    tends to let one slip through, in its own letters, even when the rest of its attempt is nonsense."""
    n = 0
    for k in ("hi", "mr"):
        if hits(texts.get(k, ""), MR_ONLY) > 0:
            n += 1
    if any(w in MR_WORDS_GU for w in _tokens(texts.get("gu", ""))):
        n += 1
    return n


def next_step(probs: dict, texts: dict, hint: str | None = None, sticky: bool = False, careful: bool = False, thorough: bool = False) -> tuple[str | None, list[str], dict]:
    """The whole language decision as ONE pure function, used by the speech worker and by the tests alike.
    probs: Whisper (base) language shares; texts: what each specialist model has written so far ("gu", "hi", "en");
    hint: the language of the sentence before ("gu" or "hi"): its model is asked first, and when its words plainly agree no other model needs to listen.
    sticky: the hint is the language this whole dictation has been in so far. Gujarati speakers use many Hindi-sounding words, and judging each sentence alone flipped single sentences into Hindi
    letters in the middle of a Gujarati dictation, so within one dictation the language only changes when the words clearly say so (Hindi words in Gujarati letters, a real English share).
    Returns (language, [models still to run], scores). While the language is None, the listed models must write the start of the recording and the function is called again.
    The cheapest evidence is used first, so a plain Gujarati sentence needs one model and a plain Hindi or English one needs two or three."""
    en = probs.get("en", 0.0)
    if thorough and not hint:                       # Voice Lab: accuracy first, every candidate model writes the sentence and the best reader decides
        need = [m for m in ["gu", "hi", "mr"] + (["en"] if en >= 0.03 else []) if m not in texts]
        if need:
            return None, need, {}
        best, scores = decide(probs, texts["gu"], texts["hi"], texts.get("en", ""))
        mt = texts.get("mr", "")
        votes = marathi_votes(texts)
        if best in ("gu", "hi") and votes >= 2 and hits_gu(texts["gu"]) < 0.4 and hits(texts["hi"], HI) < 0.3:
            best = "mr"; scores = {**scores, "mr_votes": votes}                    # two or more models let a Marathi-only word slip through
        elif best in ("gu", "hi") and mt and hits(mt, MR_ONLY) >= 0.12 and hits_gu(texts["gu"]) < 0.4 and hits(texts["hi"], HI) < 0.3:
            best = "mr"                                           # the Marathi model wrote real Marathi words (आहे, आणि, मी...) and nobody else wrote fluent Gujarati or Hindi
            scores = {**scores, "mr_words": round(hits(mt, MR_ONLY), 2)}
        return best, [], scores
    if max(probs, key=probs.get) == "en" and en >= 0.7 and not careful:      # (careful = very quiet or noisy audio, where Whisper calls plain noise English)
        # Whisper can be sure it is English when it is not (real Gujarati speech with English-sounding words was called English and then "translated" into an invented English text),
        # so the Gujarati model gets one quick look first: fluent Gujarati from it means Gujarati. English speech makes it write little or nothing sensible.
        if "gu" not in texts:
            return None, ["gu"], {}
        g_ = hits_gu(texts["gu"]); w_ = len(texts["gu"].split())
        if g_ >= 0.5 and w_ >= 4:
            return "gu", [], {"gu_words": round(g_, 2), "over_english": True}
        if g_ < 0.4 or w_ < 3:
            return "en", [], {}
    if probs.get("mr", 0.0) >= 0.6:               # Whisper is rarely sure about Marathi (on recorded Gujarati and Hindi it never gave Marathi more than 27 %), so when it is, believe it
        return "mr", [], {"mr_share": round(probs["mr"], 2)}
    if hint == "hi" and "hi" in texts and en < 0.3:
        t = texts["hi"]
        if len(t.split()) >= 2 and hits(t, HI) >= (0.05 if sticky else 0.12) and hits(t, GU_IN_DEVA) == 0 and hits(t, MR_ONLY) == 0:
            return "hi", [], {"hi_words": round(hits(t, HI), 2)}
    if hint == "hi" and "hi" not in texts:
        return None, ["hi"], {}
    if "gu" not in texts:
        return None, ["gu"], {}
    g = texts["gu"]; gu_net = hits_gu(g); words = len(g.split())
    bad = sum(1 for w in _tokens(g) if w in HI_IN_GU)
    # The Gujarati model writes HINDI speech in Gujarati letters too, using the Gujarati forms of the little words (મને, કે, છે for मुझे, के, है), so a few Gujarati-looking
    # little words prove nothing ("मुझे इंडिया के सारे बैंक्स की डिटेल चाहिए" came out as "મને ઇન્ડિયા કે સારે ચાહિયે"). Only a long, plainly Gujarati text ends the check early;
    # otherwise the Hindi model also writes the sentence and the two are compared.
    if gu_net >= 0.6 and words >= 5 and bad == 0 and en < 0.3:
        return "gu", [], {"gu_words": round(gu_net, 2)}
    if hint == "gu" and sticky and words >= 2 and bad == 0 and en < 0.3:        # a Gujarati dictation (already settled by an earlier sentence) stays Gujarati unless the words prove otherwise
        return "gu", [], {"gu_words": round(gu_net, 2), "sticky": True}
    need = [m for m in (["hi"] + (["en"] if en >= 0.03 else [])) if m not in texts]
    if need:
        return None, need, {}
    best, scores = decide(probs, texts["gu"], texts["hi"], texts.get("en", ""))
    if careful and best == "en" and not (hits_en(texts.get("en", "")) >= 0.6 and len(texts.get("en", "").split()) >= 4):
        best = max(("gu", "hi"), key=lambda k: scores.get(k, -9))             # in a very noisy recording a few English-looking words are not enough
    if sticky and hint in ("gu", "hi") and best != hint and scores.get("runner_up") == hint and scores.get("margin", 1) < 0.6:
        best = hint                                                              # inside one dictation, a close call goes to the language of the sentences before (the first sentence of a dictation is judged on its own words)
    return best, [], scores
