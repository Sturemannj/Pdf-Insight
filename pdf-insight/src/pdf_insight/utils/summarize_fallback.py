import re, math
from collections import Counter

_SENT_SPLIT = re.compile(r'(?<=[.!?])\s+')

def fallback_summarize(text:str, max_sentences:int=4):
    # enkel frekvens-basert summarizer
    sents = [s.strip() for s in _SENT_SPLIT.split(text) if s.strip()]
    if not sents:
        return ""
    words = re.findall(r"[A-Za-zÆØÅæøå0-9\-]+", text)
    if not words:
        return " ".join(sents[:max_sentences])
    freqs = Counter(w.lower() for w in words if len(w) > 2)
    scored = []
    for i, s in enumerate(sents):
        sw = re.findall(r"[A-Za-zÆØÅæøå0-9\-]+", s.lower())
        score = sum(freqs.get(w,0) for w in sw) / (len(sw) + 1)
        scored.append((score, i, s))
    top = [s for _,_,s in sorted(scored, key=lambda x: (-x[0], x[1]))[:max_sentences]]
    return " ".join(top)

def extract_keywords(text:str, top_k:int=8):
    words = re.findall(r"[A-Za-zÆØÅæøå0-9\-]+", text.lower())
    counts = Counter(w for w in words if len(w) > 3)
    common = [w for w,_ in counts.most_common(top_k*2)]
    # filtrer litt åpenbare fyllord
    stop = set(["og","som","med","for","til","den","det","eller","ikke","har","kan","fra","eller","men","er","på"])
    kws = [w for w in common if w not in stop][:top_k]
    return kws
