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
