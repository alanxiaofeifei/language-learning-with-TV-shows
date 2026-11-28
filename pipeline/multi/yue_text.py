"""Pure helpers for the Cantonese (yue) pipeline: SenseVoice output cleanup, Hong Kong character fix-ups,
VAD-segment -> cue splitting, jyutping and official written-Chinese track normalisation.

Stdlib only at import time, so asr_yue.py (funasr venv) and the ingest/extract scripts (ytdlp venv) can share it
and the unit tests run without funasr. Converters (OpenCC) and ToJyutping are passed in or imported lazily.
"""
import re

# ---- SenseVoice output ----------------------------------------------------------------------------------------
TAG = re.compile(r"<\|[^|<>]*\|>")
# Audio-event tags SenseVoice emits; a segment carrying one of these and no words is not dialogue.
EVENTS = {"Laughter", "BGM", "Applause", "Music", "Cry", "Sneeze", "Breath", "Cough", "Speech_Noise", "Noise"}
_PUNCT_ONLY = re.compile(r"^[\s\W_]*$", re.UNICODE)


def strip_tags(raw):
    """'<|yue|><|HAPPY|><|Speech|><|withitn|>你好。' -> ('你好。', ['yue', 'HAPPY', 'Speech', 'withitn'])."""
    raw = raw or ""
    tags = [t[2:-2] for t in TAG.findall(raw)]
    text = re.sub(r"\s+", " ", TAG.sub("", raw)).strip()
    return text, tags


def speech_text(raw):
    """Words of one SenseVoice result, or "" when the segment is only tags, an audio event or punctuation."""
    text, _tags = strip_tags(raw)
    if _PUNCT_ONLY.match(text): return ""
    return text


# ---- Hong Kong characters -------------------------------------------------------------------------------------
# SenseVoice writes simplified characters; OpenCC s2hk turns them into Hong Kong traditional, but it cannot tell
# 系/係 apart and maps a few colloquial Cantonese characters to their written-Chinese homographs. These fix-ups
# are heuristics for spoken Cantonese; the LLM proofread (proofread_zh.py, yue profile) has the final say.
HK_FIXES = [
    ("系", "係"),                       # 係 hai6 "to be" is far more common in dialogue than 系 "department/system"
    ("係統", "系統"), ("係列", "系列"), ("體係", "體系"), ("派係", "派系"), ("係主任", "系主任"), ("科係", "科系"),
    ("揾", "搵"), ("鐘意", "鍾意"), ("曬", "晒"), ("裏", "裡"),
]


def hk_fix(text):
    for a, b in HK_FIXES: text = text.replace(a, b)
    return text


def to_hk(text, s2hk):
    """Simplified SenseVoice text -> Hong Kong traditional; s2hk is an OpenCC-like object with .convert()."""
    return hk_fix(s2hk.convert(text or ""))


# ---- VAD segments -> cues -------------------------------------------------------------------------------------
MAX_CUE_MS = 8000
TARGET_CUE_MS = 4000
HARD_END = "。！？!?"
SENT_END = "。！？!?；;…"
SOFT = "，,、："


def _pieces(text, marks):
    """Split after any char in marks, keeping the mark with its piece; empty pieces dropped."""
    out, cur = [], ""
    for ch in text:
        cur += ch
        if ch in marks: out.append(cur); cur = ""
    if cur: out.append(cur)
    out = [p.strip() for p in out]
    return [p for p in out if p and not _PUNCT_ONLY.match(p)] or ([text.strip()] if text.strip() else [])


def _weight(s):
    return max(1, sum(1 for ch in s if not _PUNCT_ONLY.match(ch)))


def _proportional(beg, end, pieces):
    total = sum(_weight(p) for p in pieces); out = []; acc = 0
    for p in pieces:
        s = beg + round((end - beg) * acc / total); acc += _weight(p)
        e = beg + round((end - beg) * acc / total)
        out.append((s, e, p))
    return out


def split_segment(beg, end, text, max_ms=MAX_CUE_MS, target_ms=TARGET_CUE_MS):
    """One VAD segment (ms) with its recognised text -> [(start, end, text)].
    SenseVoice punctuates mostly with commas, so the text is cut after every sentence mark (。！？!?；;…) and every
    comma (，,、：); time is shared out in proportion to the number of non-punctuation characters, so cues stay
    contiguous inside the segment. Neighbouring pieces are joined again while the cue stays <= target_ms and the
    earlier piece does not end a sentence (。！？!?). A cue still longer than max_ms is cut by character count
    (_split_long, preferring a cut after a sentence-final particle). Trailing commas are dropped."""
    text = (text or "").strip()
    if not text: return []
    end = max(beg, end)
    merged = []
    for s, e, p in _proportional(beg, end, _pieces(text, SENT_END + SOFT)):
        if merged and e - merged[-1][0] <= target_ms and merged[-1][2][-1:] not in HARD_END:
            ps, _pe, pt = merged[-1]; merged[-1] = (ps, e, pt + p)
        else:
            merged.append((s, e, p))
    out = []
    for s, e, p in merged:
        for s2, e2, p2 in _split_long(s, e, p, max_ms):
            p2 = p2.rstrip(SOFT + " ")
            if p2 and not _PUNCT_ONLY.match(p2): out.append((s2, e2, p2))
    return out


# Sentence-final particles: a preferred cut point inside a long unpunctuated stretch (cut after them).
PARTICLES = set("啦啊呀嘅喎咩囉啫嘛㗎噶咧喇吖嗎呢喇噃")


def _split_long(beg, end, text, max_ms=MAX_CUE_MS):
    """A cue longer than max_ms (an unpunctuated VAD segment) -> ceil(len/max_ms) pieces of about equal character
    count, each cut moved to just after a nearby sentence-final particle when one lies within a third of a piece.
    Latin runs ("round") are never cut. Time is shared out by character count again."""
    import math
    n = math.ceil((end - beg) / max_ms) if end - beg > max_ms else 1
    if n <= 1 or len(text) < 2 * n: return [(beg, end, text)]
    step = len(text) / n; cuts = []
    for k in range(1, n):
        ideal = round(step * k); best = ideal; slack = max(1, int(step / 3))
        near = [j for j in range(max(1, ideal - slack), min(len(text) - 1, ideal + slack) + 1) if text[j - 1] in PARTICLES]
        if near: best = min(near, key=lambda j: (abs(j - ideal), j))
        while 0 < best < len(text) and text[best - 1].isascii() and text[best - 1].isalnum() and text[best].isascii() and text[best].isalnum():
            best += 1
        if (cuts[-1] if cuts else 0) < best < len(text): cuts.append(best)
    bounds = [0] + cuts + [len(text)]
    return _proportional(beg, end, [text[a:b] for a, b in zip(bounds, bounds[1:])])


def merge_vad(segments, gap_ms=250, short_ms=1500, max_ms=6000):
    """Join VAD segments [[beg, end], ...] separated by <= gap_ms when one side is shorter than short_ms and the
    result stays <= max_ms: single syllables otherwise give the ASR too little context, while natural pauses
    between full phrases stay cue boundaries (SenseVoice gives no timestamps inside a segment)."""
    out = []
    for b, e in sorted((int(b), int(e)) for b, e in segments if e > b):
        if out and b - out[-1][1] <= gap_ms and e - out[-1][0] <= max_ms and \
                min(out[-1][1] - out[-1][0], e - b) < short_ms:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([b, e])
    return out


def to_json3(results, model_name):
    """results: [(beg_ms, end_ms, raw SenseVoice text already converted to HK)] -> json3 dict with one event per cue."""
    events = []
    for beg, end, raw in results:
        text = speech_text(raw)
        for s, e, t in split_segment(beg, end, text):
            events.append({"tStartMs": int(s), "dDurationMs": max(0, int(e) - int(s)), "segs": [{"utf8": t}]})
    return {"events": events, "source": f"{model_name} yue + fsmn-vad"}


# ---- jyutping -------------------------------------------------------------------------------------------------
_TIGHT_BEFORE = "，。！？、；：,.!?;:”」』)）…"
_TIGHT_AFTER = "“「『(（"


def jyutping(text, pairs=None):
    """'佢哋喺度。OK' -> 'keoi5 dei6 hai2 dou6。OK'. One syllable per Han character (ToJyutping picks the reading
    in context); punctuation sticks to its neighbour; runs of Latin letters/digits stay as they are; characters
    without a reading are dropped. pairs: optional precomputed ToJyutping.get_jyutping_list(text) (for tests)."""
    if not text: return ""
    if pairs is None:
        import ToJyutping
        pairs = ToJyutping.get_jyutping_list(text)
    toks, word = [], ""
    for ch, jp in pairs:
        if jp:
            if word: toks.append(word); word = ""
            toks.append(jp.split()[0] if " " in jp else jp)
        elif ch.isascii() and ch.isalnum():
            word += ch
        else:
            if word: toks.append(word); word = ""
            if not ch.isspace() and not ch.isalnum(): toks.append(ch)
    if word: toks.append(word)
    out = " ".join(toks)
    for p in _TIGHT_BEFORE: out = out.replace(" " + p, p)
    for p in _TIGHT_AFTER: out = out.replace(p + " ", p)
    return " ".join(out.split())


# ---- official written-Chinese track (zh-HK, 粵語中字) -----------------------------------------------------------
def official_zh(text, t2s):
    """One official zh-HK cue -> simplified written Chinese for the `zh` field. Two speakers in one cue are
    separated by runs of ideographic spaces upstream; they become ' / '. Half-width ', ' -> '，'."""
    t = (text or "").replace("​", "")
    t = re.sub(r"[　]{2,}|　", " / ", t)
    t = re.sub(r"\s*,\s*", "，", t)
    t = re.sub(r"\s*/\s*", " / ", re.sub(r"\s+", " ", t)).strip(" /")
    return t2s.convert(t) if t2s else t
