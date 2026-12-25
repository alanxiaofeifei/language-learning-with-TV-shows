"""Shared config + helpers for the multi-show pipeline (pipeline/multi/*).

WORKDIR layout (outside Git, e.g. /workspace/tvshows-work/multi/dtt):
  youtube-official: playlist.tsv (idx, youtubeId, durationSec), subs/<id>.{zh-Hans,vi,en}.json3, audio/<id>.m4a
                    (zhAsr shows: subs/<id>.zh-Hans.asr.json3 from asr_sensevoice.py, proofread by proofread_zh.py into
                    subs/<id>.zh-Hans.json3; the official zh track of these uploads is blank)
                    (yueAsr shows: subs/<id>.yue.asr.json3 from asr_yue.py, proofread by proofread_zh.py into
                    subs/<id>.yue.json3; subs/<id>.zh-HK.json3 is the official WRITTEN-Chinese track -> zh lines)
                    (viAsr shows: subs/<id>.vi.asr.json3 from asr_zh.py (vi profile), proofread by proofread_zh.py into
                    subs/<id>.vi.json3; subs/<id>.vi-orig.json3 = YouTube auto captions, proofreading context only)
  text-only:        srt/SxxEyy.<target>.srt, episodes.json (optional titles)
  gen/<CODE>.lines.json, gen/<CODE>.phrases.json, gen/<CODE>.meta.json, gen/clips/<CODE>/*.mp3
"""
import glob, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))          # pipeline/ (llm.py)

SHOWS = {
    "dou-ting-hao": {
        "source": "youtube-official",
        "target": "zh",                       # language being learned
        "langs": ["zh", "py", "vi", "en"],    # line fields available in the reader
        "translate": [],                      # official tracks already cover zh/vi/en
        "explainLangs": ["zh", "vi"],
        "level": "HSK",                       # HSK 1-6 / 7-9
        "title": {"zh": "都挺好", "en": "All is Well"},
        "srtPrefix": "DouTingHao",
        "audience": "学习者是越南语母语者，中文已有工作水平，正在备考 HSK。越南语解释最重要，要准确、自然（北越用语）；中文解释可以很短。",
    },
    "huan-le-song": {
        # Licensed distributor channel 大劇獨播MZTV (not the production company's own channel), playlist
        # PLkvG4EWPDB0lfkMGmz15BSt3I6O_8Dmki (未刪減版, 42 eps). Its zh caption track is timing only, so zh comes
        # from our ASR (SenseVoice, asr_sensevoice.py) + LLM proofread (zhAsr); en is the official human track; vi is
        # machine-translated. Whisper (asr_zh.py) hallucinated on this show's BGM-heavy episodes, hence "asr".
        "source": "youtube-official",
        "zhAsr": True,
        "asr": "sensevoice",
        "target": "zh",
        "langs": ["zh", "py", "vi", "en"],
        "translate": ["vi"],                  # no vi track: translate_lines.py --langs vi
        "explainLangs": ["zh", "vi"],
        "level": "HSK",
        "title": {"zh": "欢乐颂", "en": "Ode to Joy"},
        "srtPrefix": "HuanLeSong",
        # Proofreading hint only (main characters and places); the official English track is the main reference.
        "names": ["安迪", "樊胜美", "曲筱绡", "关雎尔", "邱莹莹", "谭宗明", "奇点", "包奕凡", "赵启平", "王柏川",
                  "应勤", "魏渭", "欢乐颂小区", "2202"],
        "audience": "学习者是越南语母语者，中文已有工作水平，正在备考 HSK。重点是都市现代剧词汇：职场、金融投资、合租、恋爱与家庭、上海都市生活。越南语解释最重要，要准确、自然（北越用语）；中文解释可以很短。",
    },
    "kai-xin-su-di": {
        # TVB sitcom 愛·回家之開心速遞, official channel "TVB Sitcom" (TVB Anywhere Ltd), playlist
        # PLQfkll4IskLODYWs51o0W8tJqx6PR3581 "愛·回家之開心速遞 1-100 (粵語中字)"; batch 1 = playlist items 1-40
        # (playlist.tsv), items 41-100 are a later batch. Audio is spoken Cantonese; the official zh-HK track is
        # WRITTEN standard Chinese (粵語中字), so yue comes from our ASR (asr_yue.py, SenseVoiceSmall) + LLM proofread
        # (proofread_zh.py yue profile, zh-HK as context) and the official track becomes the zh line (OpenCC t2s).
        # jp = jyutping by rule (ToJyutping); vi (and zh for cues without an official line) machine-translated.
        "source": "youtube-official",
        "yueAsr": True,
        "target": "yue",
        "langs": ["yue", "jp", "zh", "vi"],
        "translate": ["zh", "vi"],            # zh only where no official cue overlaps; translate_lines fills gaps only
        "explainLangs": ["zh", "vi"],
        "level": "CEFR",                      # Cantonese has no HSK; A1..C2 is a heuristic difficulty band
        "title": {"zh": "愛·回家之開心速遞", "en": "Come Home Love: Lo and Behold"},
        "srtPrefix": "KaiXinSuDi",
        # Proofreading hint only: names read off the official zh-HK subtitles of batch 1.
        "names": ["熊家", "熊樹仁", "熊若水", "熊心如", "阿水", "阿如", "阿仁", "阿風", "安仔", "目仔", "砵仔", "根叔", "豹叔", "蓮姐"],
        "audience": "主要学习者是普通话母语者（读简体字），正在学香港粤语口语，目标是听懂、会说。中文讲解最重要：讲清这个粤语说法的意思和语气，并和普通话对比（词汇如 佢/唔/咁/嘢/睇/攞，句末语气词如 㗎/啦/喎/咩/囉，语法如 嘅/咗/緊/喺）。另一位学习者是越南语母语者（中文已有工作水平），越南语解释简短准确即可。",
    },
    "gao-nep-gao-te": {
        # Gạo nếp gạo tẻ (Sticky Rice, Plain Rice), Southern Vietnamese family drama. YouTube channel "Búp Phê Phim"
        # (VieON's promotion channel; titles say VieON exclusive), playlist PLZPkkmIqC4oicCyGb9hdYcCXeRa-QJN-g: items
        # 1-30 = Phần 1 episodes 1-30 (playlist.tsv); items 31-32 ("Tập Đặc Biệt" specials) are excluded. Part 1 has
        # 109 episodes; 31-109 are only on VieON (paid) and are NOT used. No human vi track exists (the YouTube one is
        # auto-generated and noisy), so vi = our ASR (asr_zh.py vi profile, faster-whisper) + LLM proofread
        # (proofread_zh.py vi profile, the auto captions subs/<id>.vi-orig.json3 as a second hypothesis); zh is
        # machine-translated (translate_lines.py). No en, no reading line (Vietnamese is already tone-marked).
        "source": "youtube-official",
        "viAsr": True,
        "target": "vi",
        "langs": ["vi", "zh"],
        "translate": ["zh"],
        "explainLangs": ["zh"],
        "level": "CEFR",                      # A1..C2 as a heuristic band (the vn app's 1/2/3 are "when to learn" flags)
        "title": {"zh": "糯米饭与籼米饭", "vi": "Gạo nếp gạo tẻ", "en": "Sticky Rice, Plain Rice"},
        "srtPrefix": "GaoNepGaoTe",
        # Proofreading hint only (main characters).
        "names": ["bà Mai", "Hân", "Hương", "Kiệt", "Công", "Minh", "Khoa"],
        "audience": "学习者是普通话母语者（读简体字），在学越南语，基础是北越（河内）口音；这部剧是南越（Nam bộ）口音和用词。"
                    "用自然的中文讲解：意思、语气、什么场合用；该讲声调时讲声调（六个声调、问声/跌声在南部常混读），"
                    "该讲量词时讲量词（cái/con/chiếc 等）；南部说法要注明，并给出对应的北部说法"
                    "（如 vầy/vậy、hổng/không、dzậy/vậy、ổng/ông ấy、bả/bà ấy、nghen/nhé、má/mẹ、ba/bố、thiệt/thật、"
                    "vô/vào、nè/này）；不要把南部说法当成错误。",
    },
    "friends": {
        "source": "text-only",
        "target": "en",
        "langs": ["en", "zh", "vi"],
        "translate": ["zh", "vi"],
        "explainLangs": ["zh", "vi"],
        "level": "CEFR",
        "title": {"zh": "老友记", "en": "Friends"},
        "srtPrefix": "Friends",
        "audience": "学习者一位是中文母语者（英语中上），另一位是越南语母语者。中文解释和越南语解释都要写好，各自用自然的母语。",
    },
    "seinfeld": {
        "source": "text-only",
        "tvsubtitlesId": 89,
        "target": "en",
        "langs": ["en", "zh", "vi"],
        "translate": ["zh", "vi"],
        "explainLangs": ["zh", "vi"],
        "level": "CEFR",
        "title": {"zh": "宋飞正传", "en": "Seinfeld"},
        "srtPrefix": "Seinfeld",
        "audience": "学习者一位是中文母语者（英语中上），另一位是越南语母语者。中文解释和越南语解释都要写好，各自用自然的母语。",
    },
    "silicon-valley": {
        "source": "text-only",
        "tvsubtitlesId": 1465,
        "target": "en",
        "langs": ["en", "zh", "vi"],
        "translate": ["zh", "vi"],
        "explainLangs": ["zh", "vi"],
        "level": "CEFR",
        "title": {"zh": "硅谷", "en": "Silicon Valley"},
        "srtPrefix": "SiliconValley",
        "audience": "学习者一位是中文母语者（英语中上），另一位是越南语母语者。中文解释和越南语解释都要写好，各自用自然的母语。重点关注现代科技和创业公司常用的英语词汇。",
    },
    "desperate-housewives": {
        "source": "text-only",
        "tvsubtitlesId": 29,
        "target": "en",
        "langs": ["en", "zh", "vi"],
        "translate": ["zh", "vi"],
        "explainLangs": ["zh", "vi"],
        "level": "CEFR",
        "title": {"zh": "绝望主妇", "en": "Desperate Housewives"},
        "srtPrefix": "DesperateHousewives",
        "audience": "学习者一位是中文母语者（英语中上），另一位是越南语母语者。中文解释和越南语解释都要写好，各自用自然的母语。",
    },
    "nigeru-wa-haji": {
        "source": "text-only",
        "target": "ja",
        "langs": ["ja", "reading", "zh"],
        "translate": ["zh"],
        "explainLangs": ["zh"],
        "level": "JLPT",
        "title": {"zh": "逃避虽可耻但有用", "ja": "逃げるは恥だが役に立つ"},
        "srtPrefix": "Nigeru",
        "audience": "学习者的母语是中文。用自然的中文讲解现代日常日语，按 JLPT 分级。",
    },
    "lupin": {
        "source": "text-only",
        "target": "fr",
        "langs": ["fr", "zh"],
        "translate": ["zh"],
        "explainLangs": ["zh"],
        "level": "CEFR",
        "title": {"zh": "亚森·罗宾", "fr": "Lupin"},
        "srtPrefix": "Lupin",
        "audience": "用自然的中文讲解法国法语，按 CEFR 分级。先打好法国法语基础，魁北克法语差异以后补充。",
    },
    "club-de-cuervos": {
        "source": "text-only",
        "target": "es",
        "langs": ["es", "zh"],
        "translate": ["zh"],
        "explainLangs": ["zh"],
        "level": "CEFR",
        "title": {"zh": "乌鸦俱乐部", "es": "Club de Cuervos"},
        "srtPrefix": "ClubDeCuervos",
        "subdlTmdbId": 63314,
        "subdlSeasons": [4],                  # S01–S03 have no Spanish subtitles on SubDL
        "seasonEpisodes": {4: 12},
        "audience": "用自然的中文讲解墨西哥 / 拉美西班牙语，按 CEFR 分级。遇到地区俚语（güey、no manches、chido、ahorita、¿qué onda? 等）要注明是墨西哥口语及语气轻重；和西班牙本土西语用法不同时（如 ustedes 代替 vosotros、coche/carro、ordenador/computadora）简短说明。",
    },
    "la-casa-de-las-flores": {
        "source": "text-only",
        "target": "es",
        "langs": ["es", "zh"],
        "translate": ["zh"],
        "explainLangs": ["zh"],
        "level": "CEFR",
        "title": {"zh": "花之家", "es": "La casa de las flores"},
        "srtPrefix": "LaCasaDeLasFlores",
        "subdlTmdbId": 80169,
        "subdlSeasons": [1, 2],
        "seasonEpisodes": {1: 13, 2: 9},
        "audience": "用自然的中文讲解墨西哥 / 拉美西班牙语，按 CEFR 分级。遇到地区俚语（güey、no manches、chido、ahorita、¿qué onda? 等）要注明是墨西哥口语及语气轻重；和西班牙本土西语用法不同时（如 ustedes 代替 vosotros、coche/carro、ordenador/computadora）简短说明。",
    },
    "wo-men-yu-e-de-ju-li": {
        # Taiwan Mandarin module (2019 S01, 10 eps). PTS does not publish full episodes on YouTube, so text-only;
        # learners watch via PTS+, CATCHPLAY+, HBO Max, or Prime Video. Source SRTs stay in Taiwan Traditional Chinese.
        "source": "text-only",
        "target": "zh",
        "zhScript": "zh-Hant-TW",
        "langs": ["zh", "py", "vi"],
        "translate": ["vi"],
        "explainLangs": ["zh", "vi"],
        "level": "HSK",
        "title": {"zh": "我們與惡的距離", "en": "The World Between Us"},
        "srtPrefix": "WoMenYuEDeJuLi",
        "seasonEpisodes": {1: 10},
        "names": ["宋喬安", "劉昭國", "王赦", "丁美媚", "李大芝", "李曉明", "應思聰", "應思悅", "林一駿", "宋喬平", "品味新聞台"],
        "audience": "学习者包含越南语母语者（中文已有工作水平，备考 HSK 5–9）与普通话母语者，本模块专攻台湾国语、繁体字阅读及新闻/法律/社会议题词汇。保留台湾繁体原文；讲解时指出台湾用语与大陆普通话的差异（如 品質/质量、計程車/出租车、影片/视频、軟體/软件、思覺失調症 等），越南语解释自然准确（北越用语）。",
    },
}

def cfg(show_id):
    if show_id not in SHOWS:
        sys.exit(f"unknown show {show_id}; known: {', '.join(SHOWS)}")
    return SHOWS[show_id]

def gen_dir(work):
    d = os.path.join(work, "gen"); os.makedirs(d, exist_ok=True); return d

def episodes(show_id, work):
    """[{n, code, youtubeId?, duration?, title?, srt?}] for whatever exists in WORKDIR."""
    c = cfg(show_id); out = []
    if c["source"] == "youtube-official":
        with open(os.path.join(work, "playlist.tsv"), encoding="utf-8") as f:
            for row in f:
                parts = row.rstrip("\n").split("\t")
                if len(parts) < 2 or not parts[0].strip().isdigit(): continue
                n = int(parts[0]); vid = parts[1].strip()
                dur = int(parts[2]) if len(parts) > 2 and parts[2].strip().isdigit() else None
                out.append({"n": n, "code": f"EP{n:02d}", "youtubeId": vid, "duration": dur})
    else:
        target = c["target"]
        titles = {e["code"]: e.get("title", "") for e in load(os.path.join(work, "episodes.json"), [])}
        srt_dir = os.path.join(work, "srt")
        codes = sorted(set(titles) | {
            os.path.basename(path).split(".")[0]
            for path in glob.glob(os.path.join(srt_dir, f"S??E??.{target}.srt"))
        })
        # A configured seasonEpisodes {season: count} is authoritative here too: SRTs left over from older
        # fetches (other seasons, E13 of a 12-episode season) must not shift the public numbering.
        counts = {int(k): int(v) for k, v in (c.get("seasonEpisodes") or {}).items()}
        if counts:
            def in_range(code):
                m = re.fullmatch(r"S(\d+)E(\d+)", code)
                return bool(m) and 1 <= int(m[2]) <= counts.get(int(m[1]), 0)
            codes = [code for code in codes if in_range(code)]
        for code in codes:
            srt = os.path.join(srt_dir, f"{code}.{target}.srt")
            if os.path.isfile(srt):
                out.append({"n": len(out) + 1, "code": code, "title": titles.get(code, ""), "srt": srt})
    return out

def select(eps, only):
    """--only EP01,EP02 or S01E01 or 1-2 (by n)."""
    if not only: return eps
    want = set()
    for tok in only.split(","):
        tok = tok.strip()
        m = re.fullmatch(r"(\d+)-(\d+)", tok)
        if m: want |= {e["code"] for e in eps if int(m[1]) <= e["n"] <= int(m[2])}
        else: want.add(tok.upper())
    return [e for e in eps if e["code"] in want]

def load(path, default=None):
    if not os.path.exists(path): return default
    with open(path, encoding="utf-8") as f: return json.load(f)

def save(path, obj, compact=False):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        if compact: json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
        else: json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)

JUNK = " \t\r\n,，、;；:：.。·…-–—"
def clean(text):
    """Collapse whitespace; drop stray leading/trailing punctuation (keep ?! and closing quotes)."""
    t = re.sub(r"\s+", " ", (text or "").replace("​", "")).strip()
    t = t.lstrip(JUNK)
    t = t.rstrip(" \t,，、;；:：")
    return t.strip()

def srt_ts(ms):
    ms = max(0, int(ms)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

def write_srt(path, cues):
    """cues: [(start_ms, end_ms, [text lines])]; empty texts skipped. UTF-8 BOM + CRLF for VLC on Windows."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    n = 0
    with open(path, "w", encoding="utf-8-sig", newline="\r\n") as f:
        for s, e, texts in cues:
            texts = [t for t in texts if t]
            if not texts: continue
            n += 1
            f.write(f"{n}\n{srt_ts(s)} --> {srt_ts(e)}\n" + "\n".join(texts) + "\n\n")
    return n
