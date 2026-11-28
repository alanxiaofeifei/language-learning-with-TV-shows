"""Official YouTube subtitle tracks (json3) -> aligned lines per episode.

Usage: python pipeline/multi/ingest_youtube_json3.py SHOW_ID WORKDIR [--only EP01,EP02] [--force]
zh-Hans and vi share cue timing (joined by exact cue start; a vi cue with no exact match is attached
to the line it overlaps most); en has its own timing and is attached the same way. Cues with no
overlap (e.g. title cards) become their own lines. Cues whose text is empty after cleaning are dropped.
Writes WORKDIR/gen/EPxx.lines.json = [{i,start,end,zh,py,vi,en}] (ms). Skips existing unless --force.
zhAsr shows (official zh track blank): subs/<id>.zh-Hans.json3 must be proofread_zh.py output (it carries a
"proofread" block); a missing or unproofread file (raw ASR, or the blank official track) skips the episode
and is counted as "unproofread". These shows have no vi track; translate_lines.py fills vi afterwards.
yueAsr shows (kai-xin-su-di): yue lines = subs/<id>.yue.json3 (asr_yue.py + proofread_zh.py, must carry the
"proofread" block) with jp = jyutping by rule (ToJyutping, yue_text.jyutping); zh = the official zh-HK track
(written Chinese, 粵語中字) converted to simplified (OpenCC t2s), attached by maximum time overlap: official cues are
taken in order, each used once, several may join one yue line (joined with "，" unless the first ends in
punctuation). A yue line with no overlapping official cue keeps zh "" (translate_lines.py fills it); an official
cue overlapping no yue line becomes its own line with yue "" (speech the ASR missed). Writes {i,start,end,yue,jp,zh,vi}.
viAsr shows (gao-nep-gao-te): vi lines = subs/<id>.vi.json3 (asr_zh.py vi profile + proofread_zh.py, must carry the
"proofread" block; the YouTube auto captions subs/<id>.vi-orig.json3 are never ingested), one line per cue, timing kept.
Writes {i,start,end,vi,zh} with zh "" (translate_lines.py fills it). No reading field: Vietnamese is tone-marked.
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg, episodes, select, gen_dir, save, clean
from yue_text import jyutping, official_zh

try:
    from pypinyin import lazy_pinyin, Style
except ImportError:            # pragma: no cover
    sys.exit("pypinyin missing: use /home/box/venvs/ytdlp/bin/python")

def cues(path, prep=None):
    """json3 events -> [{start, end, text}] sorted; prep(raw) runs before clean() (e.g. official_zh)."""
    if not os.path.exists(path): return []
    d = json.load(open(path, encoding="utf-8"))
    out = []
    for ev in d.get("events", []):
        if "segs" not in ev: continue
        raw = "".join(s.get("utf8", "") for s in ev["segs"])
        text = clean(prep(raw) if prep else raw)
        if not text: continue
        start = int(ev.get("tStartMs", 0)); end = start + max(0, int(ev.get("dDurationMs", 0)))
        out.append({"start": start, "end": end, "text": text})
    return sorted(out, key=lambda c: (c["start"], c["end"]))

def is_proofread(path):
    """True if path is a json3 written by proofread_zh.py (has a "proofread" block)."""
    if not os.path.exists(path): return False
    try: d = json.load(open(path, encoding="utf-8"))
    except ValueError: return False
    return isinstance(d, dict) and isinstance(d.get("proofread"), dict)

def pinyin(text):
    if not text: return ""
    toks = lazy_pinyin(text, style=Style.TONE, errors=lambda s: list(s))
    out = " ".join(t for t in toks if t != " ")
    for p in "，。！？、；：,.!?;:”」』)）":
        out = out.replace(" " + p, p)
    for p in "“「『(（":
        out = out.replace(p + " ", p)
    return " ".join(out.split())

def overlap(a, b):
    return max(0, min(a["end"], b["end"]) - max(a["start"], b["start"]))

def attach(lines, items, key):
    """Append each item's text to lines[*][key] (a list) of the line it overlaps most.
    lines and items sorted by start. Returns the lines plus new single-item lines for non-overlapping items."""
    orphans = []
    j0 = 0
    for e in items:
        if not e["text"]: continue
        best, bo = None, 0
        while j0 < len(lines) and lines[j0]["end"] < e["start"] - 10000: j0 += 1
        for j in range(j0, len(lines)):
            L = lines[j]
            if L["start"] > e["end"]: break
            o = overlap(L, e)
            if o > bo: best, bo = j, o
        if best is None:
            o = {"start": e["start"], "end": e["end"], "zh": "", "vi": [], "en": []}; o[key] = [e["text"]]; orphans.append(o)
        else: lines[best][key].append(e["text"])
    return sorted(lines + orphans, key=lambda L: (L["start"], L["end"]))

def align(zh, vi, en):
    zh = [c for c in zh if c["text"]]; vi = [c for c in vi if c["text"]]; en = [c for c in en if c["text"]]
    if zh:
        vi_by_start = {}
        for k, c in enumerate(vi): vi_by_start.setdefault(c["start"], []).append(k)
        used = set(); lines = []
        for c in zh:
            ks = vi_by_start.get(c["start"], [])
            v = []
            if ks: k = ks.pop(0); used.add(k); v = [vi[k]["text"]]
            lines.append({"start": c["start"], "end": c["end"], "zh": c["text"], "vi": v, "en": []})
        lines = attach(lines, [c for k, c in enumerate(vi) if k not in used], "vi")
    else:                                        # no zh track: fall back to vi timing
        lines = [{"start": c["start"], "end": c["end"], "zh": "", "vi": [c["text"]], "en": []} for c in vi]
    lines = attach(lines, en, "en")
    out = []
    for L in lines:
        if not (L["zh"] or L["vi"] or L["en"]): continue
        out.append({"i": len(out), "start": L["start"], "end": L["end"], "zh": L["zh"], "py": pinyin(L["zh"]),
                    "vi": " ".join(L["vi"]), "en": " ".join(L["en"])})
    return out

ZH_END = "，。！？、；：…”」』）)!?,.;:"

def join_zh(parts):
    out = ""
    for t in parts:
        out = t if not out else out + ("" if out[-1] in ZH_END else "，") + t
    return out

def align_yue(yue, off, jp=jyutping):
    """yue: proofread ASR cues; off: official written cues (already simplified). Each official cue goes, in order,
    to the yue line it overlaps most among the lines at or after the previous match; no overlap -> own line."""
    lines = [{"start": c["start"], "end": c["end"], "yue": c["text"], "zh": []} for c in yue if c["text"]]
    orphans = []; last = 0
    for e in off:
        if not e["text"]: continue
        best, bo = None, 0
        for j in range(last, len(lines)):
            L = lines[j]
            if L["start"] > e["end"]: break
            o = overlap(L, e)
            if o > bo: best, bo = j, o
        if best is None: orphans.append({"start": e["start"], "end": e["end"], "yue": "", "zh": [e["text"]]})
        else: lines[best]["zh"].append(e["text"]); last = best
    out = []
    for L in sorted(lines + orphans, key=lambda L: (L["start"], L["end"])):
        if not (L["yue"] or L["zh"]): continue
        out.append({"i": len(out), "start": L["start"], "end": L["end"], "yue": L["yue"], "jp": jp(L["yue"]) if L["yue"] else "",
                    "zh": join_zh(L["zh"]), "vi": ""})
    return out

def lines_vi(vi):
    """Proofread vi cues -> [{i,start,end,vi,zh:""}] in time order."""
    return [{"i": k, "start": c["start"], "end": c["end"], "vi": c["text"], "zh": ""} for k, c in enumerate(x for x in vi if x["text"])]

def t2s_converter():
    try:
        import opencc
    except ImportError:            # pragma: no cover
        sys.exit("opencc missing: use /home/box/venvs/ytdlp/bin/python (opencc-python-reimplemented)")
    return opencc.OpenCC("t2s")

def ingest_yue(sub, t2s):
    """Return (lines, stats), or None if the official track has no usable cues."""
    off = cues(sub("zh-HK"), lambda raw: official_zh(raw, t2s))
    if not off:
        return None
    yue = cues(sub("yue"))
    lines = align_yue(yue, off)
    return lines, {"yue": len(yue), "zhHK": len(off), "noZh": sum(1 for L in lines if L["yue"] and not L["zh"]),
                   "zhOnly": sum(1 for L in lines if not L["yue"])}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("show"); ap.add_argument("work")
    ap.add_argument("--only"); ap.add_argument("--force", action="store_true"); a = ap.parse_args()
    c = cfg(a.show)
    if c["source"] != "youtube-official": sys.exit("ingest_youtube_json3 is for youtube-official shows")
    gen = gen_dir(a.work); done = skipped = missing = unproofread = 0
    yue = bool(c.get("yueAsr")); t2s = t2s_converter() if yue else None
    for ep in select(episodes(a.show, a.work), a.only):
        out = os.path.join(gen, ep["code"] + ".lines.json")
        if os.path.exists(out) and not a.force: skipped += 1; continue
        sub = lambda lang: os.path.join(a.work, "subs", f"{ep['youtubeId']}.{lang}.json3")
        if yue:
            if not is_proofread(sub("yue")):
                unproofread += 1; print("yue not proofread yet (run asr_yue.py + proofread_zh.py)", ep["code"], ep["youtubeId"], file=sys.stderr); continue
            result = ingest_yue(sub, t2s)
            if result is None:
                missing += 1
                print("no usable official zh-HK cues", ep["code"], ep["youtubeId"], file=sys.stderr)
                continue
            lines, st = result
            save(out, lines); done += 1
            print(f"{ep['code']}: yue={st['yue']} zh-HK={st['zhHK']} -> {len(lines)} lines ({st['noZh']} without official zh, "
                  f"{st['zhOnly']} zh only)", file=sys.stderr)
            continue
        if c.get("viAsr"):
            if not is_proofread(sub("vi")):
                unproofread += 1; print("vi not proofread yet (run asr_zh.py + proofread_zh.py)", ep["code"], ep["youtubeId"], file=sys.stderr); continue
            lines = lines_vi(cues(sub("vi")))
            save(out, lines); done += 1
            print(f"{ep['code']}: vi={len(lines)} lines", file=sys.stderr)
            continue
        if c.get("zhAsr") and not is_proofread(sub("zh-Hans")):
            unproofread += 1; print("zh not proofread yet (run asr_sensevoice.py + proofread_zh.py)", ep["code"], ep["youtubeId"], file=sys.stderr); continue
        zh, vi, en = cues(sub("zh-Hans")), cues(sub("vi")), cues(sub("en"))
        if not zh and not vi:
            missing += 1; print("no subs yet", ep["code"], ep["youtubeId"], file=sys.stderr); continue
        lines = align(zh, vi, en)
        save(out, lines)
        done += 1
        print(f"{ep['code']}: zh={len(zh)} vi={len(vi)} en={len(en)} -> {len(lines)} lines", file=sys.stderr)
    out = {"written": done, "skipped": skipped, "missing": missing}
    if c.get("zhAsr") or c.get("viAsr") or yue: out["unproofread"] = unproofread
    print(json.dumps(out))

if __name__ == "__main__": main()
