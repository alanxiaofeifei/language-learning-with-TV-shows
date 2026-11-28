"""LLM proofread of ASR cues -> subs/<id>.zh-Hans.json3 (zhAsr), subs/<id>.yue.json3 (yueAsr), subs/<id>.vi.json3 (viAsr).

Usage: python pipeline/multi/proofread_zh.py SHOW_ID WORKDIR [--only EP01,EP02|1-5] [--batch 60] [--force]
One script, three language profiles (PROFILES), picked from the show config:
  zh  (zhAsr, huan-le-song): subs/<id>.zh-Hans.asr.json3 (asr_sensevoice.py) + official English track subs/<id>.en.json3.
  yue (yueAsr, kai-xin-su-di): subs/<id>.yue.asr.json3 (asr_yue.py) + official zh-HK track subs/<id>.zh-HK.json3,
      which is WRITTEN standard Chinese (粵語中字): context for names and meaning only. The model must keep the
      SPOKEN Cantonese wording (佢/唔/咁/嘅/咗/㗎 ...) in Hong Kong traditional characters, never rewrite it into
      written Chinese, and delete event tags / noise.
  vi  (viAsr, gao-nep-gao-te): subs/<id>.vi.asr.json3 (asr_zh.py vi profile) + YouTube AUTO captions
      subs/<id>.vi-orig.json3 (rolling word-level json3, deduplicated by vi_text.auto_caption_cues): a second, noisy
      hypothesis of the same speech. The model fixes mis-heard words, tone marks, names and punctuation, deletes
      hallucinations (Whisper's "Hãy subscribe cho kênh ..." outros, loops), and keeps Southern colloquial wording
      (vầy, hổng, nghen, ổng, bả, má ...) as spoken. Known boilerplate is also dropped by rule (vi_text.is_boilerplate).
Cues go to pipeline/llm.py chat_json (subscription CLIs) in batches; each batch carries the official cues
overlapping it in time, so the model can fix proper names and terms, remove ASR hallucinations (stray Latin letters,
garbage, mechanical repeats, "subscribe" boilerplate) and fix punctuation. Cue count, order and timing are kept: the
model returns [idx, text] pairs, an idx it does not return (or one outside the batch) keeps the ASR text, and a cue is
dropped only when the model returns "" for it. A reply far longer than the ASR cue (> 2x + 8 chars: text moved in
from neighbours) is rejected and the ASR text kept.
A reply without a list under "t" is retried twice. If all attempts fail, the checkpoint stays at this batch.
Output is json3 with a "proofread" block (asrSha1, counts, providers); ingest_youtube_json3.py only accepts
files carrying it, so a blank or written official track can never be ingested as the target by mistake. Episodes
whose output matches the current ASR file are skipped; progress inside an episode is checkpointed after every batch
in subs/<id>.<lang>.proofread.partial.json, so an interrupted run resumes. Token usage goes to $LLM_USAGE_LOG.
"""
import argparse, hashlib, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg, episodes, select, save, load
from llm import chat_json, USED
from vi_text import auto_caption_cues, is_boilerplate

EN_PAD_MS = 3000          # official cues this close to a batch's span are given as context
CTX_LINES = 3             # previous (already proofread) lines given as context
RETRIES = 2               # extra calls for a batch whose reply is malformed; then the episode stops unfinished

# Per target language: config flag, file suffixes (subs/<id><suffix>), meta key for the reference cue count.
PROFILES = {
    "zh": {"flag": "zhAsr", "asr": ".zh-Hans.asr.json3", "ref": ".en.json3", "out": ".zh-Hans.json3",
           "partial": ".zh-Hans.proofread.partial.json", "refMeta": "enCues", "refName": "official en"},
    "yue": {"flag": "yueAsr", "asr": ".yue.asr.json3", "ref": ".zh-HK.json3", "out": ".yue.json3",
            "partial": ".yue.proofread.partial.json", "refMeta": "zhHkCues", "refName": "official zh-HK"},
    "vi": {"flag": "viAsr", "asr": ".vi.asr.json3", "ref": ".vi-orig.json3", "out": ".vi.json3",
           "partial": ".vi.proofread.partial.json", "refMeta": "autoCues", "refName": "YouTube auto-caption"},
}

def profile(c):
    """The PROFILES entry for an ASR show config, or None (not an ASR show)."""
    prof = PROFILES.get(c.get("target"))
    return prof if prof and c.get(prof["flag"]) else None

def paths(work, vid, lang="zh"):
    """File paths for one episode; "ref" is the official context track ("en" kept as an alias for zh)."""
    prof = PROFILES[lang]; base = os.path.join(work, "subs", vid)
    p = {k: base + prof[k] for k in ("asr", "ref", "out", "partial")}
    if lang == "zh": p["en"] = p["ref"]
    return p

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

def read_ref(path, lang):
    """Context cues for one episode; vi: the rolling auto captions, deduplicated."""
    if lang == "vi": return auto_caption_cues(load(path, {}) or {})
    return read_cues(path)

def is_proofread(path, asr_sha=None):
    d = load(path) if os.path.exists(path) else None
    p = d.get("proofread") if isinstance(d, dict) else None
    return isinstance(p, dict) and (asr_sha is None or p.get("asrSha1") == asr_sha)

def mmss(ms):
    s = max(0, ms) // 1000
    return f"{s // 60:02}:{s % 60:02}"

def system(c):
    if c.get("target") == "yue": return system_yue(c)
    if c.get("target") == "vi": return system_vi(c)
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

def system_yue(c):
    names = "、".join(c.get("names", []))
    return (f"你是香港粤语影视字幕校对。剧集：TVB 处境喜剧《{c['title']['zh']}》。"
            "下面是语音识别（ASR）得到的粤语口语台词（香港繁体字），每行有编号和开始时间；另附同一时间段的官方中文字幕"
            "（“粵語中字”：书面中文翻译，不是粤语原话，时间轴不同，只用来参考人名和意思）。"
            + (f"主要人名/称呼：{names}。" if names else "") +
            "任务：逐行校对。要求："
            "1) 只改明显的识别错误：同音或近音错字（例如 噶→㗎、d→啲、系→係、架→㗎 这类按香港习惯写法改正），人名、地名、店名"
            "（参考官方字幕和人名表），标点（用中文全角标点，问句用？）。"
            "2) 必须保留粤语口语原话：佢、佢哋、唔、咁、嘅、咗、緊、喺、冇、啲、嘢、睇、攞、俾、㗎、啦、喎、咩、囉、啫 等照写；"
            "绝不能改写成书面语或普通话（不要把“佢唔係”改成“他不是”），也不要照抄官方书面字幕。"
            "3) 删除 ASR 幻觉和噪声：<|Laughter|> 之类的事件标签、拉丁字母乱码、机械重复、和台词无关的内容；"
            "整行都是噪声时返回空字符串 \"\"。"
            "4) 每行独立：不合并、不拆分、不把文字挪到别的行，不改编号；不润色，不补没说出口的话；拿不准就保留原文。"
            "5) 一律用香港繁体字。"
            "只输出 JSON：{\"t\":[[编号, \"校对后文本\"], ...]}；没有改动的行可以不输出。")

def system_vi(c):
    names = ", ".join(c.get("names", []))
    return (f"Bạn là người hiệu đính phụ đề phim Việt Nam. Phim: {c['title']['vi']} (phim truyền hình gia đình, giọng miền Nam). "
            "Dưới đây là lời thoại do máy nhận dạng giọng nói (ASR, Whisper) tạo ra, mỗi dòng có số thứ tự và thời điểm bắt đầu; "
            "kèm theo phụ đề tự động của YouTube cho cùng khoảng thời gian (một bản nhận dạng thứ hai, cũng nhiều lỗi, "
            "mốc thời gian khác, chỉ để đối chiếu)."
            + (f" Tên nhân vật chính: {names}." if names else "") +
            " Nhiệm vụ: soát từng dòng. Yêu cầu: "
            "1) Chỉ sửa lỗi nhận dạng rõ ràng: từ nghe nhầm (đối chiếu bản YouTube khi hai bản khác nhau, chọn bản hợp ngữ cảnh), "
            "dấu thanh và dấu chữ (ă â ê ô ơ ư đ), tên riêng, dấu câu (câu hỏi dùng ?), viết hoa đầu câu và tên riêng. "
            "2) Xóa ảo giác của ASR: câu quảng cáo kênh kiểu “Hãy subscribe cho kênh …”, “đăng ký kênh”, “cảm ơn các bạn đã theo dõi”, "
            "chữ vô nghĩa, cụm từ lặp đi lặp lại máy móc; nếu cả dòng là ảo giác hoặc tiếng ồn thì trả về chuỗi rỗng \"\". "
            "3) Giữ nguyên lời nói miền Nam như nhân vật nói: vầy, vậy nè, hổng, hông, nghen, nha, ổng, bả, ảnh, chỉ, má, ba, thiệt, vô, "
            "dzậy/dậy, tui, tụi mình …; KHÔNG chuẩn hóa sang giọng Bắc hay văn viết, không sửa từ địa phương thành “đúng chính tả”. "
            "4) Mỗi dòng độc lập: không gộp, không tách, không chuyển chữ sang dòng khác, không đổi số thứ tự; không trau chuốt, "
            "không thêm lời không được nói; không chắc thì giữ nguyên. "
            "Chỉ xuất JSON: {\"t\":[[số thứ tự, \"văn bản đã soát\"], ...]}; dòng không sửa thì có thể bỏ qua.")

def near_refs(chunk, en):
    """Official cues overlapping the batch span (± EN_PAD_MS)."""
    lo, hi = chunk[0]["start"] - EN_PAD_MS, max(x["start"] + x["dur"] for x in chunk) + EN_PAD_MS
    return [e for e in en if e["start"] + e["dur"] >= lo and e["start"] <= hi]

def user_prompt(chunk, en, ctx, lang="zh"):
    near = near_refs(chunk, en)
    parts = []
    label = {"yue": "官方中文字幕（书面语，仅供参考，不要照抄、不要输出）",
             "vi": "Phụ đề tự động YouTube (bản nhận dạng thứ hai, nhiều lỗi, chỉ để đối chiếu, không xuất ra)"}.get(
        lang, "官方英文字幕（仅供参考，不要翻译、不要输出）")
    if near:
        parts.append(f"{label}：\n" +
                     "\n".join(f"[{mmss(e['start'])}–{mmss(e['start'] + e['dur'])}] {e['text']}" for e in near))
    if ctx: parts.append(("Lời thoại trước đó (đã soát, chỉ để hiểu, không xuất ra)" if lang == "vi" else "上文（已校对，仅供理解，不要输出）")
                         + "：\n" + "\n".join(ctx))
    head = {"yue": "ASR 粤语台词", "vi": "Lời thoại ASR"}.get(lang, "ASR 台词")
    parts.append(head + "：\n" + "\n".join(f"{x['idx']} [{mmss(x['start'])}] {x['text']}" for x in chunk))
    return "\n\n".join(parts)

_KEY_DROP = re.compile(r"[\s\W_]+", re.UNICODE)

class BadReply(ValueError):
    """A model reply without a list under "t" (e.g. {"error": ...}): the batch failed, nothing is merged."""

def apply(chunk, reply, fixed, stats, copies=()):
    """Merge one batch reply into fixed {idx: text}; only idx inside the chunk count. copies: official texts a
    reply must not simply reproduce (yue: the written zh-HK lines); such a reply is rejected unless the ASR text
    already read the same (punctuation and spaces ignored)."""
    if not isinstance(reply, dict) or not isinstance(reply.get("t"), list):
        raise BadReply("malformed reply")
    by = {x["idx"]: x for x in chunk}
    banned = {_KEY_DROP.sub("", t) for t in copies} - {""}
    for row in reply["t"]:
        if not isinstance(row, list) or len(row) < 2 or not isinstance(row[1], str): continue
        try: i = int(row[0])
        except (TypeError, ValueError): continue
        if i not in by: continue
        new = re.sub(r"\s*\n\s*", " ", row[1]).strip(); old = by[i]["text"]
        if new and len(new) > 2 * len(old) + 8: stats["rejected"] += 1; continue
        key = _KEY_DROP.sub("", new)
        if key and key in banned and key != _KEY_DROP.sub("", old): stats["rejected"] += 1; continue
        fixed[i] = new

def proofread(c, p, batch):
    """Proofread one episode; returns stats. Writes p['out'] and removes the checkpoint at the end."""
    lang = c.get("target", "zh"); prof = PROFILES[lang]
    asr_sha = sha1(p["asr"])
    cues = [dict(x, idx=k) for k, x in enumerate(read_cues(p["asr"]))]
    en = read_ref(p["ref"], lang)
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
        user = user_prompt(chunk, en, ctx, lang)
        copies = [e["text"] for e in near_refs(chunk, en)] if lang == "yue" else ()
        for attempt in range(RETRIES + 1):
            USED.clear()
            reply = chat_json(sysmsg, user, temperature=0.1)
            providers |= USED
            try:
                apply(chunk, reply, fixed, stats, copies)
                break
            except BadReply as e:
                print(f"  batch {b // batch + 1}: {e} (attempt {attempt + 1}/{RETRIES + 1})",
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
        if lang == "vi" and is_boilerplate(text): text = ""        # Whisper outro hallucination, whatever the model said
        if not text: dropped += 1; continue
        if text != x["text"]: changed += 1
        events.append({"tStartMs": x["start"], "dDurationMs": x["dur"], "segs": [{"utf8": text}]})
    meta = {"from": os.path.basename(p["asr"]), "asrSha1": asr_sha, "cues": len(cues), "kept": len(events),
            "changed": changed, "dropped": dropped, "rejected": stats["rejected"], prof["refMeta"]: len(en),
            "providers": sorted(providers)}
    save(p["out"], {"events": events, "source": "ASR + LLM proofread", "proofread": meta}, compact=True)
    if os.path.exists(p["partial"]): os.remove(p["partial"])
    return meta

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("show"); ap.add_argument("work"); ap.add_argument("--only")
    ap.add_argument("--batch", type=int, default=60); ap.add_argument("--force", action="store_true"); a = ap.parse_args()
    c = cfg(a.show); prof = profile(c)
    if not prof: sys.exit("proofread_zh is for zhAsr / yueAsr / viAsr shows")
    if a.batch < 1: ap.error("--batch must be >= 1")
    done = skipped = missing = 0
    for ep in select(episodes(a.show, a.work), a.only):
        p = paths(a.work, ep["youtubeId"], c["target"])
        if not os.path.exists(p["asr"]):
            missing += 1; print(f"{ep['code']}: no ASR yet", file=sys.stderr); continue
        if not a.force and is_proofread(p["out"], sha1(p["asr"])): skipped += 1; continue
        if a.force and os.path.exists(p["partial"]): os.remove(p["partial"])
        if not os.path.exists(p["ref"]): print(f"{ep['code']}: no {prof['refName']} track; proofreading without it", file=sys.stderr)
        print(f"{ep['code']} {ep['youtubeId']}:", file=sys.stderr, flush=True)
        m = proofread(c, p, a.batch); done += 1
        print(f"{ep['code']}: {m['cues']} cues, {m['changed']} changed, {m['dropped']} dropped, {m['rejected']} rejected",
              file=sys.stderr, flush=True)
    print(json.dumps({"written": done, "skipped": skipped, "missing": missing}))

if __name__ == "__main__": main()
