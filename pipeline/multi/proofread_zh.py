"""LLM proofread of Mandarin ASR cues -> subs/<id>.zh-Hans.json3 (zhAsr shows).

Usage: python pipeline/multi/proofread_zh.py SHOW_ID WORKDIR [--only EP01,EP02|1-5] [--batch 60] [--force]
Reads subs/<id>.zh-Hans.asr.json3 (asr_sensevoice.py) and the official English track subs/<id>.en.json3. Cues go to
pipeline/llm.py chat_json (subscription CLIs) in batches; each batch carries the English cues overlapping it in
time, so the model can fix proper names and terms, remove ASR hallucinations (stray Latin letters, garbage,
mechanical repeats, "subscribe" boilerplate) and fix punctuation. Cue count, order and timing are kept: the model
returns [idx, text] pairs, an idx it does not return (or one outside the batch) keeps the ASR text, and a cue is
dropped only when the model returns "" for it. A reply far longer than the ASR cue (text moved in from
neighbours) is rejected and the ASR text kept. A reply without a list under "t" (e.g. {"error": ...}) is a failed
batch: it is retried twice, then the run stops with the checkpoint still at that batch ({"t": []} = no changes).
Output is json3 with a "proofread" block (asrSha1, counts, providers); ingest_youtube_json3.py only accepts
zh files carrying it, so the blank official zh track can never be ingested by mistake. Episodes whose output
matches the current ASR file are skipped; progress inside an episode is checkpointed after every batch in
subs/<id>.zh-Hans.proofread.partial.json, so an interrupted run resumes. Token usage goes to $LLM_USAGE_LOG.
"""
import argparse, hashlib, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg, episodes, select, save, load
from llm import chat_json, USED

EN_PAD_MS = 3000          # English cues this close to a batch's span are given as context
CTX_LINES = 3             # previous (already proofread) lines given as context
RETRIES = 2               # extra calls for a batch whose reply is malformed; then the episode stops unfinished

def paths(work, vid):
    base = os.path.join(work, "subs", vid)
    return {"asr": base + ".zh-Hans.asr.json3", "en": base + ".en.json3", "out": base + ".zh-Hans.json3",
            "partial": base + ".zh-Hans.proofread.partial.json"}

def sha1(path):
    with open(path, "rb") as f: return hashlib.sha1(f.read()).hexdigest()

def read_cues(path):
    """json3 events with text, in file order: [{start, dur, text}] (ms)."""
    d = load(path, {}) or {}; out = []
    for ev in d.get("events", []):
        if "segs" not in ev: continue
        text = re.sub(r"\s+", " ", "".join(s.get("utf8", "") for s in ev["segs"])).strip()
        if not text: continue
        out.append({"start": int(ev.get("tStartMs", 0)), "dur": max(0, int(ev.get("dDurationMs", 0))), "text": text})
    return out

def is_proofread(path, asr_sha=None):
    d = load(path) if os.path.exists(path) else None
    p = d.get("proofread") if isinstance(d, dict) else None
    return isinstance(p, dict) and (asr_sha is None or p.get("asrSha1") == asr_sha)

def mmss(ms):
    s = max(0, ms) // 1000
    return f"{s // 60:02}:{s % 60:02}"

def system(c):
    names = "、".join(c.get("names", []))
    return (f"你是中文影视字幕校对。剧集：《{c['title']['zh']}》（{c['title']['en']}）。"
            "下面是语音识别（ASR）得到的普通话台词，每行有编号和开始时间；另附同一时间段的官方英文字幕（时间轴不同，仅作参考）。"
            + (f"主要人名/地名：{names}。" if names else "") +
            "任务：逐行校对。要求："
            "1) 只改明显的识别错误：同音或近音错字，人名、地名、公司名、术语（参考英文字幕和人名表），标点（用中文全角标点，问句用？）。"
            "2) 删除 ASR 幻觉：和台词无关的拉丁字母乱码、无意义字符、机械重复的语气词或短语、“字幕由…提供”“请订阅/点赞”之类；整行都是幻觉或噪声时返回空字符串 \"\"。"
            "3) 每行独立：不合并、不拆分、不把文字挪到别的行，不改编号；不润色，不把口语改成书面语，不补没说出口的话；拿不准就保留原文。"
            "4) 一律用简体中文。"
            "只输出 JSON：{\"t\":[[编号, \"校对后文本\"], ...]}；没有改动的行可以不输出。")

def user_prompt(chunk, en, ctx):
    lo, hi = chunk[0]["start"] - EN_PAD_MS, max(x["start"] + x["dur"] for x in chunk) + EN_PAD_MS
    near = [e for e in en if e["start"] + e["dur"] >= lo and e["start"] <= hi]
    parts = []
    if near:
        parts.append("官方英文字幕（仅供参考，不要翻译、不要输出）：\n" +
                     "\n".join(f"[{mmss(e['start'])}–{mmss(e['start'] + e['dur'])}] {e['text']}" for e in near))
    if ctx: parts.append("上文（已校对，仅供理解，不要输出）：\n" + "\n".join(ctx))
    parts.append("ASR 台词：\n" + "\n".join(f"{x['idx']} [{mmss(x['start'])}] {x['text']}" for x in chunk))
    return "\n\n".join(parts)

class BadReply(ValueError):
    """A model reply without a list under "t" (e.g. {"error": ...}): the batch failed, nothing is merged."""

def apply(chunk, reply, fixed, stats):
    """Merge one batch reply into fixed {idx: text}; only idx inside the chunk count. {"t": []} is valid (nothing
    to change); a reply without a list under "t" raises BadReply before anything is merged."""
    if not isinstance(reply, dict) or not isinstance(reply.get("t"), list):
        raise BadReply(f"reply without a list under 't': {str(reply)[:200]}")
    by = {x["idx"]: x for x in chunk}
    for row in reply["t"]:
        if not isinstance(row, list) or len(row) < 2 or not isinstance(row[1], str): continue
        try: i = int(row[0])
        except (TypeError, ValueError): continue
        if i not in by: continue
        new = re.sub(r"\s*\n\s*", " ", row[1]).strip(); old = by[i]["text"]
        if new and len(new) > 2 * len(old) + 8: stats["rejected"] += 1; continue
        fixed[i] = new

def proofread(c, p, batch):
    """Proofread one episode; returns stats. Writes p['out'] and removes the checkpoint at the end."""
    asr_sha = sha1(p["asr"])
    cues = [dict(x, idx=k) for k, x in enumerate(read_cues(p["asr"]))]
    en = read_cues(p["en"])
    part = load(p["partial"]) if os.path.exists(p["partial"]) else None
    if not (isinstance(part, dict) and part.get("asrSha1") == asr_sha):
        part = {"asrSha1": asr_sha, "next": 0, "fixed": {}, "rejected": 0, "providers": []}
    fixed = {int(k): v for k, v in part["fixed"].items()}
    stats = {"rejected": int(part.get("rejected", 0))}; providers = set(part.get("providers", []))
    sysmsg = system(c)
    for b in range(int(part["next"]), len(cues), batch):
        chunk = cues[b:b + batch]
        ctx = [fixed.get(x["idx"], x["text"]) for x in cues[max(0, b - CTX_LINES):b]]
        ctx = [t for t in ctx if t]
        user = user_prompt(chunk, en, ctx)
        for attempt in range(RETRIES + 1):
            USED.clear()
            reply = chat_json(sysmsg, user, temperature=0.1)
            providers |= USED
            try: apply(chunk, reply, fixed, stats); break
            except BadReply as e:
                print(f"  batch {b // batch + 1}: malformed reply (attempt {attempt + 1}/{RETRIES + 1}): {e}",
                      file=sys.stderr, flush=True)
                if attempt == RETRIES:       # checkpoint stays at this batch; a later run resumes here
                    raise RuntimeError(f"batch at cue {b}: no valid reply after {RETRIES + 1} attempts") from e
        part.update(next=b + len(chunk), fixed={str(k): v for k, v in fixed.items()},
                    rejected=stats["rejected"], providers=sorted(providers))
        save(p["partial"], part, compact=True)
        print(f"  batch {b // batch + 1}/{(len(cues) + batch - 1) // batch}", file=sys.stderr, flush=True)
    events = []; changed = dropped = 0
    for x in cues:
        text = fixed.get(x["idx"], x["text"])
        if not text: dropped += 1; continue
        if text != x["text"]: changed += 1
        events.append({"tStartMs": x["start"], "dDurationMs": x["dur"], "segs": [{"utf8": text}]})
    meta = {"from": os.path.basename(p["asr"]), "asrSha1": asr_sha, "cues": len(cues), "kept": len(events),
            "changed": changed, "dropped": dropped, "rejected": stats["rejected"], "enCues": len(en),
            "providers": sorted(providers)}
    save(p["out"], {"events": events, "source": "ASR + LLM proofread", "proofread": meta}, compact=True)
    if os.path.exists(p["partial"]): os.remove(p["partial"])
    return meta

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("show"); ap.add_argument("work"); ap.add_argument("--only")
    ap.add_argument("--batch", type=int, default=60); ap.add_argument("--force", action="store_true"); a = ap.parse_args()
    c = cfg(a.show)
    if not c.get("zhAsr"): sys.exit("proofread_zh is for zhAsr shows")
    if a.batch < 1: ap.error("--batch must be >= 1")
    done = skipped = missing = 0
    for ep in select(episodes(a.show, a.work), a.only):
        p = paths(a.work, ep["youtubeId"])
        if not os.path.exists(p["asr"]):
            missing += 1; print(f"{ep['code']}: no ASR yet", file=sys.stderr); continue
        if not a.force and is_proofread(p["out"], sha1(p["asr"])): skipped += 1; continue
        if a.force and os.path.exists(p["partial"]): os.remove(p["partial"])
        if not os.path.exists(p["en"]): print(f"{ep['code']}: no en track; proofreading without it", file=sys.stderr)
        print(f"{ep['code']} {ep['youtubeId']}:", file=sys.stderr, flush=True)
        m = proofread(c, p, a.batch); done += 1
        print(f"{ep['code']}: {m['cues']} cues, {m['changed']} changed, {m['dropped']} dropped, {m['rejected']} rejected",
              file=sys.stderr, flush=True)
    print(json.dumps({"written": done, "skipped": skipped, "missing": missing}))

if __name__ == "__main__": main()
