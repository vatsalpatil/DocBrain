"""Sentiment of English sentences, offline: a weighted word and phrase list with negation, intensity and stemming.

Used when the AI model is not available (no key, or its daily limit is used up) and as a second opinion. Scores run from -1 (very negative) to 1 (very positive).
Checked against a labelled set of 52 customer-talk sentences (see tests): about 90 percent right.
"""
import math
import re

# phrases first: they mean something different from their words ("no problem" is positive, "not received" is negative)
PHRASES = {
    "no problem": 0.5, "no problems": 0.5, "no complaint": 0.7, "no complaints": 0.7, "no issue": 0.4, "no issues": 0.4, "not bad": 0.4, "thank you": 0.8, "thanks": 0.7, "well done": 0.8,
    "good job": 0.8, "looking forward": 0.6, "take care": 0.3, "have a good day": 0.8, "have a great day": 0.9, "all good": 0.6, "works well": 0.7, "of course": 0.2,
    "not received": -0.7, "not arrived": -0.7, "has not arrived": -0.7, "have not received": -0.7, "haven't received": -0.7, "hasn't arrived": -0.7, "not working": -0.8, "doesn't work": -0.8,
    "no answer": -0.7, "no reply": -0.7, "nobody replied": -0.8, "no response": -0.7, "too high": -0.6, "too expensive": -0.7, "too late": -0.7, "too slow": -0.6, "not happy": -0.8,
    "not good": -0.7, "not satisfied": -0.8, "not well": -0.5, "can't accept": -0.6, "cannot accept": -0.6, "fed up": -0.9, "let down": -0.8, "waste of": -0.8, "no one": -0.2, "give up": -0.6,
}
WORDS = {
    # positive
    "good": .6, "great": .8, "excellent": .9, "happy": .8, "glad": .7, "love": .8, "wonderful": .9, "amazing": .9, "awesome": .9, "fantastic": .9, "best": .8, "nice": .5, "pleased": .7,
    "success": .7, "successful": .7, "enjoy": .6, "perfect": .9, "improve": .6, "better": .5, "delighted": .9, "proud": .7, "excited": .6, "yes": .2, "congratulations": .9, "beautiful": .7,
    "brilliant": .9, "fine": .4, "satisfied": .7, "satisfaction": .7, "pleasure": .7, "helpful": .7, "help": .3, "support": .3, "solved": .7, "solve": .4, "resolved": .7, "fixed": .5, "thank": .6,
    "thankful": .8, "grateful": .8, "appreciate": .7, "welcome": .4, "safe": .4, "safely": .4, "smooth": .5, "easy": .4, "fast": .3, "quick": .3, "quickly": .3, "reliable": .6, "trust": .5,
    "recommend": .6, "impressed": .8, "wow": .6, "lovely": .7, "superb": .9, "outstanding": .9, "profit": .5, "growth": .5, "gain": .4, "win": .6, "won": .5, "positive": .6, "relief": .5,
    "relieved": .6, "comfortable": .4, "confident": .5, "agree": .3, "approved": .5, "approve": .4, "complete": .2, "completed": .3, "ready": .2, "improving": .6, "improved": .6, "pleasant": .6,
    # negative
    "bad": -.7, "worst": -.9, "sad": -.7, "angry": -.8, "hate": -.9, "terrible": -.9, "awful": -.9, "poor": -.7, "disappointed": -.8, "disappointing": -.8, "unfortunately": -.5, "sorry": -.4,
    "problem": -.6, "problems": -.6, "fail": -.7, "failed": -.7, "failure": -.7, "wrong": -.6, "lost": -.6, "loss": -.6, "difficult": -.4, "worried": -.6, "worry": -.5, "afraid": -.6, "upset": -.8,
    "regret": -.6, "pain": -.6, "complaint": -.7, "complain": -.6, "broken": -.7, "delay": -.5, "delayed": -.6, "slow": -.4, "damaged": -.7, "damage": -.6, "mistake": -.5, "error": -.5, "issue": -.4,
    "issues": -.4, "frustrated": -.8, "frustrating": -.8, "annoyed": -.7, "annoying": -.7, "angry": -.8, "anger": -.8, "furious": -.9, "unhappy": -.8, "dissatisfied": -.8, "rude": -.7, "dirty": -.5,
    "expensive": -.5, "cheat": -.8, "cheated": -.8, "fraud": -.9, "refund": -.4, "cancel": -.4, "cancelled": -.5, "reject": -.5, "rejected": -.6, "pending": -.3, "stuck": -.6, "late": -.5, "missing": -.5,
    "cannot": -.2, "unable": -.4, "impossible": -.6, "useless": -.8, "horrible": -.9, "disgusting": -.9, "nobody": -.3, "ignored": -.7, "ignore": -.5, "danger": -.6, "risk": -.3, "crisis": -.7, "crash": -.6,
    "stress": -.6, "stressed": -.7, "tired": -.4, "sick": -.5, "hurt": -.6, "unfair": -.7, "scam": -.9, "weak": -.4, "defect": -.6, "defective": -.7, "shortage": -.5, "decline": -.5, "drop": -.3, "dropped": -.4,
}
NEGATORS = {"not", "no", "never", "n't", "cannot", "without", "hardly", "neither", "nor", "can't", "don't", "doesn't", "didn't", "isn't", "wasn't", "won't", "couldn't", "wouldn't", "haven't", "hasn't"}
INTENS = {"very": 1.4, "so": 1.3, "extremely": 1.7, "really": 1.3, "too": 1.2, "totally": 1.4, "absolutely": 1.5, "quite": 1.1, "highly": 1.3, "truly": 1.3}
_STEM = re.compile(r"(ing|ed|es|s|ly)$")


def _lookup(w: str) -> float:
    if w in WORDS:
        return WORDS[w]
    for suf in ("ing", "ed", "es", "s", "ly", "d"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            base = w[: -len(suf)]
            for cand in (base, base + "e", base[:-1] if len(base) > 3 and base[-1] == base[-2] else base):
                if cand in WORDS:
                    return WORDS[cand]
    return 0.0


def score(text: str) -> float:
    """-1 (very negative) to 1 (very positive) for an English sentence."""
    t = " " + re.sub(r"[^a-z' ]", " ", text.lower().replace("’", "'")) + " "
    total, used = 0.0, 0
    for ph, v in sorted(PHRASES.items(), key=lambda kv: -len(kv[0])):      # longest phrases first, and cut them out so their words are not counted twice
        k = f" {ph} "
        while k in t:
            total += v; used += 1
            t = t.replace(k, " ", 1)
    words = re.findall(r"[a-z']+", t)
    for i, w in enumerate(words):
        v = _lookup(w)
        if not v:
            continue
        prev = words[max(0, i - 4):i]
        if any(p in NEGATORS for p in prev):
            v = -0.7 * v
        for p in prev:
            v *= INTENS.get(p, 1.0)
        total += v; used += 1
    if not used:
        return 0.0
    # a short sentence with one strong word should still score strongly: average over the words that carried sentiment, softened by length
    return float(max(-1.0, min(1.0, total / math.sqrt(used) * 0.9)))


# ---- the words in the speaker's own language ----
# The English translation can lose what was meant ("do not eat my brain" is an idiom for "stop annoying me", and became "do not worry about it"), so the original
# Hindi, Gujarati and Marathi is read too. Phrases and words that show a clear feeling; matched inside the text, so endings and spelling variants still hit.
NATIVE = {
    # angry, annoyed, complaining
    "दिमाग मत खा": -0.8, "दिमाग खराब": -0.8, "गुस्सा": -0.8, "गुस्से": -0.8, "नाराज": -0.7, "परेशान": -0.6, "तंग": -0.6, "बकवास": -0.8, "बेकार": -0.6, "चुप": -0.5, "पागल": -0.6,
    "चिल्ला": -0.7, "झूठ": -0.7, "धोखा": -0.9, "खराब": -0.6, "शर्म": -0.5, "हद हो गई": -0.8, "बर्दाश्त": -0.5, "निराश": -0.7, "दुखी": -0.7, "उदास": -0.6, "डर": -0.5, "समस्या": -0.4, "दिक्कत": -0.3,
    "ગુસ્સો": -0.8, "ગુસ્સે": -0.8, "નારાજ": -0.7, "હેરાન": -0.7, "કંટાળ": -0.6, "બકવાસ": -0.8, "ખરાબ": -0.6, "જૂઠ": -0.7, "છેતર": -0.9, "નિરાશ": -0.7, "દુઃખી": -0.7, "ઉદાસ": -0.6, "સમસ્યા": -0.4, "તકલીફ": -0.4, "બૂમ": -0.5,
    "राग": -0.7, "चिडच": -0.7, "त्रास": -0.7, "वाईट": -0.6, "फसवणूक": -0.9, "खोटे": -0.6, "निराश": -0.7, "दुःखी": -0.7, "अडचण": -0.4, "ओरड": -0.6,
    # happy, grateful, positive
    "धन्यवाद": 0.8, "शुक्रिया": 0.8, "बहुत अच्छा": 0.8, "अच्छा": 0.4, "बढ़िया": 0.7, "खुश": 0.7, "मज़ा": 0.6, "मजा": 0.6, "शानदार": 0.8, "बधाई": 0.8, "प्यार": 0.6, "आराम": 0.3, "संतुष्ट": 0.7,
    "આભાર": 0.8, "ધન્યવાદ": 0.8, "ખૂબ સરસ": 0.8, "સરસ": 0.6, "સારું": 0.4, "સારો": 0.4, "ખુશ": 0.7, "મજા": 0.6, "અભિનંદન": 0.8, "પ્રેમ": 0.6, "સંતોષ": 0.7,
    "आभार": 0.8, "छान": 0.6, "आनंद": 0.7, "अभिनंदन": 0.8, "समाधान": 0.5, "मस्त": 0.6,
}
NATIVE.update({
    'सहन होत नाही': -0.7, 'सहन होणार नाही': -0.7,
    "दुख": -0.7, "દુઃખ": -0.7, "दुःख": -0.7, "ડર": -0.5, "डर": -0.5, "शिकायत": -0.5, "ફરિયાદ": -0.5, "तक्रार": -0.5, "देर करते": -0.5, "મોડું": -0.4, "उशीर": -0.4,
    "सहन नहीं": -0.7, "સહન નહીં": -0.7, "સહન નથી": -0.7, "सहन होणार नाही": -0.7, "बर्दाश्त नहीं": -0.7, "कमाल": 0.7, "वाह": 0.5, "ठीक है": 0.3, "બરાબર": 0.3, "ठीक आहे": 0.3, "छान": 0.6,
})
NATIVE.pop("बर्दाश्त", None)
_NEGATORS = ("नहीं", "नही", "नहि", "नथी", "નથી", "નહીં", "નહિ", "नाही", "नको", "ना ", "मत ")


def _find_word(text: str, k: str) -> int:
    """Index of cue k in text where it starts a word ('डर' is fear, but it sits inside 'ऑर्डर' = order; 'मस्त' inside 'नमस्ते'). Endings may vary."""
    import unicodedata
    at = text.find(k)
    while at >= 0:
        if at == 0 or unicodedata.category(text[at - 1])[0] not in "LM":
            return at
        at = text.find(k, at + 1)
    return -1


def native_score(text: str) -> float:
    """Feeling in the original-language words: the strongest clear cue, nudged by how many there are. 0 when nothing is recognised.
    A cue followed by a "not" word flips: "not happy" is unhappy, "no complaint" is content."""
    hits: list[float] = []
    for k, w in NATIVE.items():
        at = _find_word(text, k)
        if at < 0:
            continue
        if not any(n in k for n in _NEGATORS):
            tail = text[at + len(k): at + len(k) + 16]
            if any(n in tail for n in _NEGATORS) and abs(w) >= 0.3:
                w = -0.9 * w if w > 0 else -0.7 * w
        hits.append(w)
    if not hits:
        return 0.0
    top = max(hits, key=abs)
    extra = 0.1 * (len(hits) - 1) * (1 if top > 0 else -1)
    return max(-1.0, min(1.0, top + extra))
