"""Fill missing translations in gen/<CODE>.lines.json with the LLM (pipeline/llm.py: subscription CLIs).

Usage: python pipeline/multi/translate_lines.py SHOW_ID WORKDIR [--only S01E01] [--langs zh,vi] [--batch 80]
Only lines missing a target field are sent; the file is saved after every batch, so re-runs resume
(idempotent per episode). Usage is appended to $LLM_USAGE_LOG if set. Keys come from env only.
Chinese sources (huan-le-song: --langs vi) get the official English cue of each line as context.
Cantonese source (kai-xin-su-di: default --langs zh,vi): zh is filled only where the official written track left
it empty (Cantonese -> Mandarin); a line's existing official zh is never overwritten and is shown to the model as
context for the vi translation. Lines with official zh but no yue (speech the ASR missed) get vi from the zh.
Vietnamese source (gao-nep-gao-te: --langs zh): Southern colloquial Vietnamese -> natural simplified Chinese; character
names stay in Vietnamese (with tone marks) so the learner recognises them in the audio, kinship terms by meaning.
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg, episodes, select, gen_dir, save, load, clean
from llm import chat_json, USED

NAMES = {"zh": "简体中文（自然口语，像国内字幕组，不要翻译腔）", "vi": "越南语（北越河内自然口语，称呼按人物关系用 anh/chị/em/mình/cậu/tớ 等）",
         "en": "English (natural spoken)"}

SOURCE_NAMES = {"ja": "日语", "fr": "法国法语", "es": "拉美西班牙语（墨西哥）", "vi": "越南语（南越口语）"}

def system(c, langs):
    want = "；".join(f"{k} = {NAMES[k]}" for k in langs)
    source = c["target"]
    title = c["title"].get(source) if source in SOURCE_NAMES else c["title"]["en"]
    label = SOURCE_NAMES.get(source, "")
    names = "保留原名" if label else "保留英文原名"
    if source == "zh":           # Chinese drama: Hán-Việt names in Vietnamese; English-named characters keep them
        if c.get("zhScript") == "zh-Hant-TW":
            label = "台湾繁体中文"
            names = "越南语里用汉越音（如 宋喬安 → Tống Kiều An、王赦 → Vương Xá、劉昭國 → Lưu Chiêu Quốc），注意保留台湾用语语境（如 思覺失調症、計程車、品質、新聞台）"
        else:
            label, names = "中文", "越南语里用汉越音（如 樊胜美 → Phàn Thắng Mỹ），本来用英文名的人物（如 安迪 → Andy）用英文名"
        if "en" in c["langs"]: names += "；行尾〔英文〕是官方英文字幕，只作理解参考，不要输出"
    if source == "vi":           # Southern Vietnamese drama -> Chinese for a Mandarin-native learner
        names = ("保留越南语原名并带声调符号（如 Hân、Hương），不要音译成汉字；称呼（anh/chị/em/má/ba/cô/dì/ông/bà/con）"
                 "按人物关系和语气译成自然的中文（哥/姐/妈/爸/阿姨…），nghen/nha/hả/nè 这类南部语气词译出语气，不要硬译")
    if source == "yue":          # Hong Kong Cantonese: zh = Mandarin written Chinese, names in Hán-Việt for vi
        label = "香港粤语口语"
        names = ("中文里照写原名；越南语里用汉越音（如 熊若水 → Hùng Nhược Thủy），“阿X”“X仔”这类昵称可保留汉越音或按意思称呼；"
                 "zh 要译成自然的普通话书面字幕（佢→他/她、唔→不、咗→了、嘅→的），不要留粤语字；"
                 "行尾〔官方中文〕是官方书面字幕，只作理解参考，不要输出")
    return (f"你是影视字幕译者。剧集：{title}（{c['title']['zh']}）。把每行{label}字幕译成：{want}。"
            f"要求：逐行对应、不合并不拆分；保留语气和笑点，俚语按意思译；人名{names}；[声音描述] 也简短翻译并保留方括号。"
            f"只输出 JSON：{{\"t\":[[行号, {', '.join(json.dumps(k) for k in langs)}], ...]}}，每个输入行一项。")

def has_source(L, src):
    """Line has text to translate from: the target field, or (yue) the official zh when the ASR has no line."""
    return bool(L.get(src) or (src == "yue" and L.get("zh")))

def line(L, src, c):
    """One prompt row; Chinese sources add the official English cue, Cantonese the official zh, as context."""
    if src == "yue" and not L.get("yue"): return f"{L['i']}: （无粤语台词，按官方中文翻译）〔官方中文：{L['zh']}〕"
    row = f"{L['i']}: {L[src]}"
    if src == "zh" and "en" in c["langs"] and L.get("en"): row += f"  〔英文：{L['en']}〕"
    if src == "yue" and L.get("zh"): row += f"  〔官方中文：{L['zh']}〕"
    return row

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("show"); ap.add_argument("work")
    ap.add_argument("--only"); ap.add_argument("--langs"); ap.add_argument("--batch", type=int, default=80); a = ap.parse_args()
    c = cfg(a.show)
    langs = [x for x in (a.langs.split(",") if a.langs else c["translate"]) if x]
    if any(k not in c["translate"] for k in langs):
        ap.error(f"{a.show} supports translation only into: {', '.join(c['translate']) or 'none'}")
    if not langs: print(json.dumps({"note": "nothing to translate for " + a.show})); return
    src = c["target"]; gen = gen_dir(a.work); total = 0; run_used = set()
    for ep in select(episodes(a.show, a.work), a.only):
        path = os.path.join(gen, ep["code"] + ".lines.json")
        lines = load(path)
        if not lines: continue
        todo = [L for L in lines if has_source(L, src) and any(not L.get(k) for k in langs)]
        if not todo: continue
        by_i = {L["i"]: L for L in lines}
        USED.clear()                      # meta records only this episode's providers
        for b in range(0, len(todo), a.batch):
            chunk = todo[b:b + a.batch]
            first = chunk[0]["i"]
            ctx = [by_i[j][src] for j in range(max(0, first - 4), first) if j in by_i and by_i[j].get(src)]
            user = (("上文（仅供理解，不要输出）：\n" + "\n".join(ctx) + "\n\n") if ctx else "") + \
                   "字幕：\n" + "\n".join(line(L, src, c) for L in chunk)
            got = chat_json(system(c, langs), user, temperature=0.3).get("t", []); run_used |= USED
            n = 0; sent = {L["i"] for L in chunk}
            for row in got:
                if not isinstance(row, list) or len(row) < 1 + len(langs): continue
                try: i = int(row[0])
                except (TypeError, ValueError): continue
                if i not in sent: continue          # only lines of this batch (never one with no source text)
                for k, v in zip(langs, row[1:]):
                    if isinstance(v, str) and v.strip() and not by_i[i].get(k): by_i[i][k] = clean(v) or v.strip(); n += 1
            save(path, lines); total += n
            print(f"{ep['code']} batch {b // a.batch + 1}/{(len(todo) + a.batch - 1) // a.batch}: {n} fields", file=sys.stderr)
        meta_p = os.path.join(gen, ep["code"] + ".meta.json"); meta = load(meta_p, {}) or {}
        meta["translate"] = sorted(set(meta.get("translate", [])) | USED); save(meta_p, meta)
    print(json.dumps({"filled": total, "providers": sorted(run_used)}))

if __name__ == "__main__": main()
