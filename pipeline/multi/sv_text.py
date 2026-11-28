"""Pure helpers for SenseVoice ASR output (any language): tag stripping, VAD-segment merging, cue splitting at
punctuation with time shared by character count, json3 building.

Stdlib only, so asr_sensevoice.py (funasr venv) can use it and the unit tests run without funasr/opencc.
Character conversion (OpenCC t2s / s2hk) is done by the caller before to_json3; this module never imports it.
Note: yue_text.py on the feat/hk-sitcom branch (asr_yue.py) carries a copy of this logic with the Cantonese
particles hard-wired; a later cleanup should make it import strip_tags / speech_text / merge_vad / split_segment /
to_json3 from here (passing particles=YUE_PARTICLES) and keep only its HK fix-ups, jyutping and zh-HK helpers.
"""
import math, re

# ---- SenseVoice output ----------------------------------------------------------------------------------------
TAG = re.compile(r"<\|[^|<>]*\|>")
# Audio-event tags SenseVoice emits; a segment carrying one of these and no words is not dialogue.
EVENTS = {"Laughter", "BGM", "Applause", "Music", "Cry", "Sneeze", "Breath", "Cough", "Speech_Noise", "Noise"}
_PUNCT_ONLY = re.compile(r"^[\s\W_]*$", re.UNICODE)


def strip_tags(raw):
    """'<|zh|><|NEUTRAL|><|Speech|><|withitn|>你好。' -> ('你好。', ['zh', 'NEUTRAL', 'Speech', 'withitn'])."""
    raw = raw or ""
    tags = [t[2:-2] for t in TAG.findall(raw)]
    text = re.sub(r"\s+", " ", TAG.sub("", raw)).strip()
    return text, tags


def speech_text(raw):
    """Words of one SenseVoice result, or "" when the segment is only tags, an audio event or punctuation."""
    text, _tags = strip_tags(raw)
    return "" if _PUNCT_ONLY.match(text) else text


# ---- VAD segments ---------------------------------------------------------------------------------------------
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


# ---- one segment -> cues --------------------------------------------------------------------------------------
MAX_CUE_MS = 8000
TARGET_CUE_MS = 4000
HARD_END = "。！？!?"
SENT_END = "。！？!?；;…"
SOFT = "，,、："
# Sentence-final particles: preferred cut points inside a long unpunctuated stretch (cut after them).
ZH_PARTICLES = frozenset("吧啊呀呢吗嘛啦哦呗喔哈嘞咯")
YUE_PARTICLES = frozenset("啦啊呀嘅喎咩囉啫嘛㗎噶咧喇吖嗎呢噃")


def _pieces(text, marks):
    """Split after any char in marks, keeping the mark with its piece; punctuation-only pieces dropped."""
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
        out.append((s, beg + round((end - beg) * acc / total), p))
    return out


def _split_long(beg, end, text, max_ms, particles):
    """A cue longer than max_ms -> ceil(dur/max_ms) pieces of about equal character count, each cut moved to just
    after a nearby particle when one lies within a third of a piece. Latin runs ("OK", "2202") are never cut."""
    n = math.ceil((end - beg) / max_ms) if end - beg > max_ms else 1
    if n <= 1 or len(text) < 2 * n: return [(beg, end, text)]
    step = len(text) / n; cuts = []
    for k in range(1, n):
        ideal = round(step * k); best = ideal; slack = max(1, int(step / 3))
        near = [j for j in range(max(1, ideal - slack), min(len(text) - 1, ideal + slack) + 1) if text[j - 1] in particles]
        if near: best = min(near, key=lambda j: (abs(j - ideal), j))
        while 0 < best < len(text) and text[best - 1].isascii() and text[best - 1].isalnum() \
                and text[best].isascii() and text[best].isalnum():
            best += 1
        if (cuts[-1] if cuts else 0) < best < len(text): cuts.append(best)
    bounds = [0] + cuts + [len(text)]
    return _proportional(beg, end, [text[a:b] for a, b in zip(bounds, bounds[1:])])


def split_segment(beg, end, text, max_ms=MAX_CUE_MS, target_ms=TARGET_CUE_MS, particles=ZH_PARTICLES):
    """One VAD segment (ms) with its recognised text -> [(start, end, text)].
    The text is cut after every sentence mark (。！？!?；;…) and comma (，,、：); time is shared out in proportion to
    the number of non-punctuation characters, so cues stay contiguous inside the segment. Neighbouring pieces are
    joined again while the cue stays <= target_ms and the earlier piece does not end a sentence (。！？!?). A cue
    still longer than max_ms is cut by character count (preferring a cut after a particle). Trailing commas dropped."""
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
        for s2, e2, p2 in _split_long(s, e, p, max_ms, particles):
            p2 = p2.rstrip(SOFT + " ")
            if p2 and not _PUNCT_ONLY.match(p2): out.append((s2, e2, p2))
    return out


# ---- json3 ----------------------------------------------------------------------------------------------------
def to_json3(results, source, particles=ZH_PARTICLES, max_ms=MAX_CUE_MS):
    """results: [(beg_ms, end_ms, SenseVoice text, already character-converted; tags are stripped here)]
    -> {"events": [{tStartMs, dDurationMs, segs: [{utf8}]}], "source": source}, one event per cue."""
    events = []
    for beg, end, raw in results:
        for s, e, t in split_segment(beg, end, speech_text(raw), max_ms=max_ms, particles=particles):
            events.append({"tStartMs": int(s), "dDurationMs": max(0, int(e) - int(s)), "segs": [{"utf8": t}]})
    return {"events": events, "source": source}
