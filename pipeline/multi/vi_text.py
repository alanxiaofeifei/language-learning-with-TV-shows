"""Vietnamese text helpers for the viAsr pipeline (gao-nep-gao-te). Pure functions, stdlib only.

- auto_caption_cues(json3): YouTube AUTO captions (vi-orig, rolling word-level json3) -> clean, non-overlapping
  cues, used only as a second hypothesis when proofreading our ASR (never shown, never ingested).
- is_boilerplate(text): Whisper's well-known Vietnamese hallucinations ("Hãy subscribe cho kênh ...").
- fold(text): matching key for phrase <-> line matching: case, spacing and punctuation tolerant but diacritic-exact
  (ma / má / mà / mả / mã / mạ stay distinct), with old/new tone placement folded (hoà = hòa, thuỷ = thủy).
"""
import re
import unicodedata

def _words(text):
    return " ".join((text or "").split())

def _overlap(prev, cur):
    """Number of leading words of cur that repeat the trailing words of prev (rolling captions); 0 if < 2 words
    unless cur repeats all of prev."""
    p, c = prev.split(" "), cur.split(" ")
    for k in range(min(len(p), len(c) - 1), 0, -1):
        if p[-k:] == c[:k] and (k >= 2 or k == len(p)): return k
    return 0

MAX_CUE_MS = 10000       # a cue before a long silence stays on screen; as context it only covers its own words

def auto_caption_cues(d):
    """json3 dict -> [{start, dur, text}] (ms). Drops the "\\n" append events, ends each cue where the next one starts
    (the rolling window keeps two lines on screen, so durations overlap) and at most MAX_CUE_MS after its start; while the
    previous cue is still displayed, drops exact repeats of it and strips words a cue repeats from its end."""
    raw = []
    for ev in (d or {}).get("events", []) or []:
        if "segs" not in ev: continue
        text = _words("".join(s.get("utf8", "") for s in ev["segs"]))
        if not text: continue
        raw.append((int(ev.get("tStartMs", 0)), max(0, int(ev.get("dDurationMs", 0))), text))
    raw.sort(key=lambda r: r[0])
    out = []; shown_until = None                # when the previous cue leaves the (rolling) screen
    for k, (s, dur, text) in enumerate(raw):
        end = s + min(dur, MAX_CUE_MS)
        if k + 1 < len(raw): end = min(end, max(s, raw[k + 1][0]))
        if out and s <= shown_until:             # repeats only count while the previous cue is still displayed
            prev = out[-1]
            if text == prev["text"]:
                prev["dur"] = max(prev["dur"], end - prev["start"]); shown_until = max(shown_until, s + dur); continue
            n = _overlap(prev["text"], text)
            if n: text = " ".join(text.split(" ")[n:])
        out.append({"start": s, "dur": end - s, "text": text}); shown_until = s + dur
    return out

# Whisper (large-v3 family) on Vietnamese audio often emits YouTube outro lines from its training data.
_BOILER = re.compile(
    r"\bsubscribe\b|ghiền mì gõ|la la school|"
    r"(hãy|nhớ|đừng quên)\s+(đăng\s*ký|like|bấm)\s.*\bkênh\b|"
    r"để không bỏ lỡ (những|các) video|"
    r"cảm ơn (các bạn|mọi người) đã (theo dõi|xem|lắng nghe)|"
    r"hẹn gặp lại (các bạn )?trong (những|các) video",
    re.IGNORECASE)

def is_boilerplate(text):
    return bool(text) and _BOILER.search(unicodedata.normalize("NFC", text)) is not None

_TONES = "̣̀́̃̉"          # huyền, sắc, ngã, hỏi, nặng (NFD combining marks)
_OLD_PLACEMENT = re.compile(rf"([oO])([aAeE])([{_TONES}])(?!\w)|([uU])([yY])([{_TONES}])(?!\w)")

def fold(text):
    """Matching key: NFC, casefold, tone placement folded to the new style (oà -> òa, oé -> óe, uỷ -> ủy at the
    end of a syllable), every run of non-letters/digits -> one space. Diacritics are kept."""
    s = unicodedata.normalize("NFD", (text or "").casefold())
    s = _OLD_PLACEMENT.sub(lambda m: (m[1] + m[3] + m[2]) if m[1] else (m[4] + m[6] + m[5]), s)
    s = unicodedata.normalize("NFC", s)
    return " ".join("".join(ch if ch.isalnum() else " " for ch in s).split())

def contains_words(key, line_key):
    """Whole-syllable containment on fold() outputs ("an" never matches inside "ăn" or "bàn")."""
    return bool(key) and bool(line_key) and f" {key} " in f" {line_key} "
