"""Pick ~15 useful phrases per episode with level + configured explanation languages.

Usage: python pipeline/multi/extract_phrases_multi.py SHOW_ID WORKDIR [--only EP01] [--n 15] [--force]
Writes gen/<CODE>.phrases.json. Skips episodes that already have one unless --force.
Phrases must occur in their source line (else re-located in nearby lines, else dropped).
zh shows get pypinyin readings by rule; levels are HSK bands (HSK1..HSK6, HSK7-9) JLPT (N5..N1), or CEFR (A1..C2).
fr/es (CEFR) match whole words only and have no reading field; ja matches substrings and keeps a kana reading.
yue (kai-xin-su-di): spoken Cantonese phrases (HK traditional) explained for a Mandarin native (contrast with
Mandarin), CEFR-style A1..C2 bands as a heuristic (Cantonese has no HSK); substring match on traditional text
(textmatch.norm "yue"); jp = jyutping by rule (ToJyutping), read in the context of the source line when the phrase
occurs there verbatim. Prompt lines carry the official written zh as meaning context.
vi (gao-nep-gao-te): Southern Vietnamese phrases explained in Chinese for a Mandarin native whose base is Northern
Vietnamese (tones, classifiers, Southern vs Northern words), CEFR-style A1..C2 bands as a heuristic; whole-syllable
match that is case/space/punctuation tolerant but diacritic-exact (textmatch.norm "vi"); no reading field.
Prompt lines carry the machine zh translation as meaning context.
"""
import argparse, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg, episodes, select, gen_dir, save, load
from llm import chat_json, USED
from textmatch import norm, matches

LEVELS = {"JLPT": ["N5", "N4", "N3", "N2", "N1"], "HSK": ["HSK1", "HSK2", "HSK3", "HSK4", "HSK5", "HSK6", "HSK7-9"], "CEFR": ["A1", "A2", "B1", "B2", "C1", "C2"]}

def system(c, n):
    reading = ""
    example = "中文或英文"
    if c["target"] == "vi":
        example = "越南语"
        what = ("从越南语字幕里挑出最值得学的口语说法、固定搭配或句式（1–8 个音节，从原句里原样截取，保留原拼写和声调符号）。"
                "优先日常高频、离开剧情也能直接用的；也要挑南部特有的说法（如 vầy、hổng、nghen、ổng、bả、má、thiệt、vô、nè、dzậy），"
                "并在讲解里给出对应的北部说法。避开人名、粗口和剧情专有词。行尾〔中文〕是机器翻译，只帮助理解，不要从里面截取。"
                "level 用 CEFR 风格 A1/A2/B1/B2/C1/C2（按普通话母语者学越南语的难度估计）。")
    elif c["target"] == "yue":
        example = "粤语"
        what = ("从粤语口语字幕里挑出最值得学的粤语说法：口语词、句末语气词搭配、固定说法或句式（1–10 个字，从原句里原样截取，保留香港繁体字）。"
                "优先和普通话不同、日常常用的：佢/佢哋、唔、咁、嘢、睇、攞、俾、搵、喺、冇、啲、嘅、咗、緊、㗎、啦、喎、咩、囉、啫 等；"
                "避开人名和剧情专有词。行尾〔官方中文〕是官方书面字幕，只帮助理解意思，不要从里面截取。"
                "level 用 CEFR 风格 A1/A2/B1/B2/C1/C2（粤语没有官方分级，按普通话母语者学粤语的难度估计）。")
    elif c["target"] == "zh":
        if c.get("zhScript") == "zh-Hant-TW":
            what = ("从台湾繁体中文字幕里挑出最值得学的词语、固定搭配、口语句式或社会/新闻/法律表达（2–12 个汉字，从原句里原样截取，保留台湾繁体字）。"
                    "level 用新 HSK 等级：HSK1…HSK6 或 HSK7-9（取该表达整体的难度）。优先 HSK5 以上、以及台湾国语和大陆普通话有差异的表达；讲解时指出对应的大陆说法。")
        else:
            what = ("从中文字幕里挑出最值得学的词语、固定搭配、口语句式或成语（2–12 个汉字，从原句里原样截取）。"
                    "level 用新 HSK 等级：HSK1…HSK6 或 HSK7-9（取该表达整体的难度）。优先 HSK4 以上、考试和日常都常用的；避开人名和剧情专有词。")
    elif c["target"] in ("ja", "fr", "es"):
        japanese = c["target"] == "ja"
        example = {"ja": "日语", "fr": "法语", "es": "西班牙语"}[c["target"]]
        level = "JLPT：N5/N4/N3/N2/N1" if japanese else "CEFR：A1/A2/B1/B2/C1/C2"
        what = (f"从{example}字幕里原样截取实用的日常口语表达、固定搭配或句式。"
                f"level 用 {level}，按整个表达的难度分级。避开人名和剧情专有词。")
        if japanese:
            reading = '"reading":"短语在原句中的读法，使用平假名",'
    else:
        what = ("从英文字幕里挑出最值得学的口语表达、短语动词、习语或句式（1–8 个词，从原句里原样截取）。"
                "level 用 CEFR：A2/B1/B2/C1/C2。优先地道、高频、能离开剧情直接用的；粗口、人名、剧情专有内容不要。")
    meanings = {"zh": "普通话意思" if c["target"] == "yue" else "中文意思", "vi": "越南语意思", "en": "English gloss"}
    meaning = ",".join(f'"meaning_{k}":"{meanings[k]}"' for k in meaning_langs(c))
    fields = {
        "explain_vi": "越南语讲解：意思、语气、和近义说法的区别（1–2 句）",
        "explain_zh": "中文讲解（1 句）",
        "usage_vi": f"越南语：什么场合用 + 一个自编新例句（附{example}原文）",
        "usage_zh": "中文：什么场合用 + 一个自编新例句",
    }
    if c["target"] == "vi":
        fields.update({
            "explain_zh": "中文讲解：意思和语气；涉及声调、量词、称呼或南部说法时点出来（南部说法写出对应的北部说法），1–2 句",
            "usage_zh": "中文：什么场合用 + 一个自编新越南语例句（附中文意思）",
        })
    if c["target"] == "yue":
        fields.update({
            "explain_zh": "中文讲解：意思和语气，并和普通话对比（对应的普通话怎么说，用词/语气词/语法哪里不同），1–2 句",
            "usage_zh": "中文：什么场合用 + 一个自编新粤语例句（附普通话意思）",
            "explain_vi": "越南语讲解：意思和语气（1 句）",
        })
    explanations = ",".join(f'"{k}":"{v}"' for k, v in fields.items() if k.split("_")[1] in c["explainLangs"])
    return (f"你是语言老师。{c['audience']}\n{what}\n挑 {n} 条，按出现顺序，不要重复。每条输出："
            f'{{"idx":字幕行号,"phrase":"原文片段","level":"…",{meaning},{reading}{explanations}}}。'
            '例句必须自编，不能抄剧中台词。只输出 JSON {"phrases":[...]}。')

def prompt_line(L, src):
    row = f"{L['i']}: {L[src]}"
    if src == "yue" and L.get("zh"): row += f"  〔官方中文：{L['zh']}〕"
    if src == "vi" and L.get("zh"): row += f"  〔中文：{L['zh']}〕"
    return row

def phrase_jyutping(phrase, line, get_list=None):
    """Jyutping of a phrase by rule. When the phrase occurs verbatim in its line, the readings ToJyutping chose for
    the whole line are sliced out (context picks polyphones such as 行 hong4/haang4); otherwise the phrase alone."""
    from yue_text import jyutping
    if get_list is None:
        import ToJyutping
        get_list = ToJyutping.get_jyutping_list
    pos = line.find(phrase) if phrase and line else -1
    if pos >= 0:
        pairs = get_list(line)
        if len(pairs) == len(line): return jyutping(phrase, pairs[pos:pos + len(phrase)])
    return jyutping(phrase, get_list(phrase))

def meaning_langs(c):
    langs = [k for k in c["explainLangs"] if k != c["target"]]
    return langs + ["en"] if c["target"] == "zh" else langs

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("show"); ap.add_argument("work")
    ap.add_argument("--only"); ap.add_argument("--n", type=int, default=15); ap.add_argument("--force", action="store_true"); a = ap.parse_args()
    c = cfg(a.show); src = c["target"]; zh = src == "zh"; gen = gen_dir(a.work); total = 0; run_used = set()
    substring = src in ("zh", "ja", "yue")
    if zh:
        from ingest_youtube_json3 import pinyin
    for ep in select(episodes(a.show, a.work), a.only):
        out = os.path.join(gen, ep["code"] + ".phrases.json")
        if os.path.exists(out) and not a.force: continue
        lines = load(os.path.join(gen, ep["code"] + ".lines.json"))
        if not lines: continue
        usable = [L for L in lines if L.get(src) and not re.fullmatch(r"\[.*\]", L[src])]
        user = f"《{c['title']['zh']}》{ep['code']} 字幕：\n" + "\n".join(prompt_line(L, src) for L in usable)
        USED.clear()                      # meta records only this episode's providers
        got = chat_json(system(c, a.n), user, temperature=0.3).get("phrases", [])
        run_used |= USED
        by_i = {L["i"]: L for L in lines}; res, seen = [], set()
        for p in got:
            phrase = (p.get("phrase") or "").strip().strip("，。,.!?！？")
            if not phrase: continue
            try: i = int(p.get("idx"))
            except (TypeError, ValueError): i = -1
            key = norm(phrase, zh, src)
            if not key or key in seen: continue
            cand = [i] + [j for d in range(1, 4) for j in (i - d, i + d)]
            hit = next((j for j in cand if j in by_i and matches(key, norm(by_i[j].get(src), zh, src), substring, src)), None)
            if hit is None:
                hit = next((L["i"] for L in usable if matches(key, norm(L[src], zh, src), substring, src)), None)
            if hit is None: print("drop (not in source)", ep["code"], phrase, file=sys.stderr); continue
            seen.add(key); L = by_i[hit]
            lv = str(p.get("level", "")).upper().replace(" ", "")
            lv = next((x for x in LEVELS[c["level"]] if x.upper() == lv), None) or ("HSK7-9" if zh and lv.startswith("HSK7") else None)
            card = {"id": f"{ep['code'].lower()}-{len(res) + 1:02d}", "ep": ep["n"], "code": ep["code"], "line": hit,
                    "start": L["start"], "end": L["end"], "phrase": phrase, "level": lv}
            for field in ("explain", "usage"):
                for lang in c["explainLangs"]:
                    key = f"{field}_{lang}"
                    card[key] = (p.get(key) or "").strip()
            for lang in ("zh", "vi", "en") if "vi" in c["explainLangs"] else meaning_langs(c):
                key = f"meaning_{lang}"
                if p.get(key): card[key] = str(p[key]).strip()
            if zh: card["py"] = pinyin(phrase)
            if src == "yue": card["jp"] = phrase_jyutping(phrase, L.get("yue", ""))
            reading = p.get("reading")
            if src == "ja" and isinstance(reading, str) and reading.strip():
                card["reading"] = reading.strip()
            res.append(card)
        save(out, res); total += len(res)
        meta_p = os.path.join(gen, ep["code"] + ".meta.json"); meta = load(meta_p, {}) or {}
        meta["phrases"] = sorted(USED); save(meta_p, meta)
        print(f"{ep['code']}: {len(res)} phrases", file=sys.stderr)
    print(json.dumps({"phrases": total, "providers": sorted(run_used)}))

if __name__ == "__main__": main()
