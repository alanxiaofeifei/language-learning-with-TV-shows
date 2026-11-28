"""kai-xin-su-di (youtube-official, yue from our SenseVoice ASR + LLM proofread, zh from the official written track).
Offline: no funasr, the LLM is stubbed, files only in temp folders. Text is synthetic (not from any show)."""
import json, os, sys, unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "pipeline" / "multi"))
import yue_text
from yue_text import (strip_tags, speech_text, hk_fix, to_hk, split_segment, merge_vad, to_json3, jyutping,
                      official_zh, MAX_CUE_MS)
import proofread_zh
import translate_lines
import extract_phrases_multi
import build_show_data
from common import cfg, load, save
from textmatch import norm, matches

SHOW, VID = "kai-xin-su-di", "vidY0000001"

try:
    import ToJyutping  # noqa: F401
    HAVE_JP = True
except ImportError:          # pragma: no cover
    HAVE_JP = False
try:
    import opencc
    HAVE_CC = True
except ImportError:          # pragma: no cover
    HAVE_CC = False
try:
    import ingest_youtube_json3
    HAVE_INGEST = True
except SystemExit:           # pragma: no cover (pypinyin missing outside the pipeline venv)
    HAVE_INGEST = False


def json3(cues, **extra):
    return {"events": [{"tStartMs": s, "dDurationMs": d, "segs": [{"utf8": t}]} for s, d, t in cues], **extra}


class Upper:
    """OpenCC-like stub: maps a few simplified characters to traditional."""
    MAP = str.maketrans({"们": "們", "个": "個", "说": "說", "话": "話", "这": "這", "对": "對"})
    def convert(self, s): return s.translate(self.MAP)


def pairs(text, table):
    """Fake ToJyutping.get_jyutping_list: [(char, reading or None)]."""
    return [(ch, table.get(ch)) for ch in text]


JP = {"佢": "keoi5", "哋": "dei6", "喺": "hai2", "度": "dou6", "你": "nei5", "好": "hou2", "唔": "m4", "係": "hai6",
      "我": "ngo5", "嘅": "ge3", "行": "haang4", "銀": "ngan4"}


class Config(unittest.TestCase):
    def test_show(self):
        c = cfg(SHOW)
        self.assertEqual((c["source"], c["target"], c["level"], c["srtPrefix"]), ("youtube-official", "yue", "CEFR", "KaiXinSuDi"))
        self.assertEqual(c["langs"], ["yue", "jp", "zh", "vi"])
        self.assertEqual(c["translate"], ["zh", "vi"]); self.assertEqual(c["explainLangs"], ["zh", "vi"])
        self.assertTrue(c["yueAsr"]); self.assertNotIn("zhAsr", c); self.assertNotIn("yueAsr", cfg("huan-le-song"))
        self.assertEqual(c["title"]["zh"], "愛·回家之開心速遞")
        self.assertIn("普通话母语", c["audience"])
        self.assertTrue(c["names"])

    def test_srt_pairs_skip_readings(self):
        self.assertEqual(build_show_data.srt_pairs(cfg(SHOW)), [("yue", "zh"), ("yue", "vi")])
        self.assertEqual(build_show_data.srt_pairs(cfg("huan-le-song")), [("zh", "vi"), ("zh", "en")])
        self.assertEqual(build_show_data.srt_pairs(cfg("friends")), [("en", "zh"), ("en", "vi")])


class SenseVoiceOutput(unittest.TestCase):
    def test_strip_tags(self):
        self.assertEqual(strip_tags("<|yue|><|HAPPY|><|Speech|><|withitn|>你好呀。"),
                         ("你好呀。", ["yue", "HAPPY", "Speech", "withitn"]))
        self.assertEqual(strip_tags(None), ("", []))

    def test_event_only_segments_are_dropped(self):
        for raw in ("<|yue|><|NEUTRAL|><|Laughter|><|woitn|>", "<|nospeech|><|EMO_UNKNOWN|><|BGM|><|woitn|>",
                    "<|yue|><|Applause|><|withitn|>。", "   "):
            self.assertEqual(speech_text(raw), "", raw)
        self.assertEqual(speech_text("<|yue|><|Laughter|><|withitn|>哈，佢喺度。"), "哈，佢喺度。")

    def test_hk_conversion_and_fixes(self):
        self.assertEqual(hk_fix("佢系老師，讀電腦系統"), "佢係老師，讀電腦系統")
        self.assertEqual(hk_fix("我好鐘意，揾晒"), "我好鍾意，搵晒")
        self.assertEqual(to_hk("我们系一个人", Upper()), "我們係一個人")
        if HAVE_CC:
            self.assertEqual(to_hk("佢哋系唔系喺度？", opencc.OpenCC("s2hk")), "佢哋係唔係喺度？")


class Cues(unittest.TestCase):
    def test_split_at_punctuation_by_character_count(self):
        cues = split_segment(1000, 4000, "佢喺度。你好唔好？")
        self.assertEqual([c[2] for c in cues], ["佢喺度。", "你好唔好？"])
        self.assertEqual(cues[0][0], 1000); self.assertEqual(cues[-1][1], 4000)
        self.assertEqual(cues[0][1], cues[1][0])                     # contiguous
        self.assertEqual(cues[0][1], 1000 + round(3000 * 3 / 7))      # 3 of 7 characters

    def test_commas_join_short_pieces_and_trailing_comma_dropped(self):
        self.assertEqual(split_segment(0, 2000, "喂，你好，"), [(0, 2000, "喂，你好")])
        long = "我哋聽日一齊去飲茶啦，" * 3                               # 27 chars over 9 s, commas only
        cues = split_segment(0, 9000, long)
        self.assertGreater(len(cues), 1)
        self.assertTrue(all(e - s <= 4000 for s, e, _ in cues))
        self.assertTrue(all(not t.endswith("，") for _, _, t in cues))

    def test_long_unpunctuated_segment_is_cut_near_a_particle(self):
        text = "我今日去咗街市買餸啦跟住返屋企煮飯俾佢哋食"
        cues = split_segment(0, 12000, text)
        self.assertEqual(len(cues), 2)
        self.assertEqual(cues[0][2], "我今日去咗街市買餸啦")
        self.assertEqual("".join(c[2] for c in cues), text)
        self.assertTrue(all(e - s <= MAX_CUE_MS for s, e, _ in cues))

    def test_latin_words_are_not_cut(self):
        cues = split_segment(0, 17000, "一二三四五六七八九十round一二三四五六七八九十")
        self.assertTrue(any("round" in t for _, _, t in cues))

    def test_merge_vad(self):
        self.assertEqual(merge_vad([[0, 400], [500, 3000], [3100, 6000], [9000, 9300]]), [[0, 3000], [3100, 6000], [9000, 9300]])
        self.assertEqual(merge_vad([[2000, 2500], [0, 1000], [1100, 1400], [5, 5]]), [[0, 1400], [2000, 2500]])

    def test_to_json3(self):
        out = to_json3([(1000, 3000, "<|yue|><|Speech|><|withitn|>佢喺度。你好。"), (5000, 6000, "<|yue|><|Laughter|><|woitn|>")], "SenseVoiceSmall")
        self.assertEqual(out["events"], [{"tStartMs": 1000, "dDurationMs": 1200, "segs": [{"utf8": "佢喺度。"}]},
                                         {"tStartMs": 2200, "dDurationMs": 800, "segs": [{"utf8": "你好。"}]}])
        self.assertIn("SenseVoiceSmall", out["source"])


class Jyutping(unittest.TestCase):
    def test_rule_based_with_given_pairs(self):
        s = "佢哋喺度。OK，你D嘢？"
        self.assertEqual(jyutping(s, pairs(s, dict(JP, 嘢="je5"))), "keoi5 dei6 hai2 dou6。 OK， nei5 D je5？")
        s = "「你好」 A 123"
        self.assertEqual(jyutping(s, pairs(s, JP)), "「nei5 hou2」 A 123")
        self.assertEqual(jyutping(""), "")

    @unittest.skipUnless(HAVE_JP, "ToJyutping not installed")
    def test_real_tojyutping(self):
        self.assertEqual(jyutping("佢哋喺度。"), "keoi5 dei6 hai2 dou6。")
        self.assertEqual(jyutping("我哋行街啦！"), "ngo5 dei6 haang4 gaai1 laa1！")

    def test_phrase_jyutping_uses_line_context(self):
        line = "去銀行行吓"
        ctx = {"銀": "ngan4", "行": "hong4", "去": "heoi3", "吓": "haa5"}
        def get_list(t):        # context-sensitive fake: the 2nd 行 of the line reads haang4
            out = pairs(t, ctx)
            if t == line: out[3] = ("行", "haang4")
            return out
        self.assertEqual(extract_phrases_multi.phrase_jyutping("行吓", line, get_list), "haang4 haa5")
        self.assertEqual(extract_phrases_multi.phrase_jyutping("銀行", line, get_list), "ngan4 hong4")
        self.assertEqual(extract_phrases_multi.phrase_jyutping("行吓", "", get_list), "hong4 haa5")   # not in line


class OfficialTrack(unittest.TestCase):
    def test_official_zh_normalisation(self):
        self.assertEqual(official_zh("多謝…　　　好呀", None), "多謝… / 好呀")
        self.assertEqual(official_zh("小心, 慢慢行", None), "小心，慢慢行")
        if HAVE_CC:
            self.assertEqual(official_zh("這個說話, 對嗎？", opencc.OpenCC("t2s")), "这个说话，对吗？")
        self.assertEqual(official_zh("這個, 對", Upper()), "這個，對")   # stub leaves traditional alone

    @unittest.skipUnless(HAVE_INGEST, "pypinyin missing")
    def test_align_by_overlap_in_order_each_once(self):
        yue = [{"start": 0, "end": 2000, "text": "佢喺度"}, {"start": 2000, "end": 5000, "text": "你好唔好"},
               {"start": 9000, "end": 10000, "text": "唔係"}]
        off = [{"start": 100, "end": 1800, "text": "他在这里"}, {"start": 2100, "end": 3000, "text": "你好吗"},
               {"start": 3100, "end": 4900, "text": "还好吧"}, {"start": 6000, "end": 7000, "text": "听不见的话"}]
        lines = ingest_youtube_json3.align_yue(yue, off, jp=lambda t: "jp:" + t)
        self.assertEqual([(L["yue"], L["zh"]) for L in lines],
                         [("佢喺度", "他在这里"), ("你好唔好", "你好吗，还好吧"), ("", "听不见的话"), ("唔係", "")])
        self.assertEqual([L["i"] for L in lines], [0, 1, 2, 3])
        self.assertEqual(lines[0]["jp"], "jp:佢喺度"); self.assertEqual(lines[2]["jp"], "")
        self.assertEqual(set(lines[0]), {"i", "start", "end", "yue", "jp", "zh", "vi"})
        self.assertTrue(all(L["vi"] == "" for L in lines))
        self.assertEqual(ingest_youtube_json3.join_zh(["好！", "走吧"]), "好！走吧")

    @unittest.skipUnless(HAVE_INGEST, "pypinyin missing")
    def test_official_cue_never_goes_back_to_an_earlier_line(self):
        yue = [{"start": 0, "end": 2000, "text": "甲"}, {"start": 2000, "end": 4000, "text": "乙"}]
        off = [{"start": 2100, "end": 3900, "text": "X"}, {"start": 1500, "end": 2100, "text": "Y"}]   # Y overlaps 甲 more
        lines = ingest_youtube_json3.align_yue(yue, off, jp=lambda t: "")
        self.assertEqual([(L["yue"], L["zh"]) for L in lines], [("甲", ""), ("乙", "X，Y")])


@unittest.skipUnless(HAVE_INGEST and HAVE_CC and HAVE_JP, "requires pypinyin, opencc and ToJyutping")
class IngestGate(unittest.TestCase):
    def test_only_proofread_yue_is_ingested(self):
        with TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "subs"))
            with open(os.path.join(tmp, "playlist.tsv"), "w", encoding="utf-8") as f: f.write(f"1\t{VID}\t1300\n")
            sub = lambda lang: os.path.join(tmp, "subs", f"{VID}.{lang}.json3")
            save(sub("yue.asr"), json3([(0, 2000, "佢喺度")]))
            save(sub("zh-HK"), json3([(100, 1800, "他在這裡")]))
            run = lambda: self._run(tmp)
            self.assertEqual(run()["unproofread"], 1)
            save(sub("yue"), json3([(0, 2000, "佢喺度。")], proofread={"asrSha1": "x"}))
            self.assertEqual(run()["written"], 1)
            lines = load(os.path.join(tmp, "gen", "EP01.lines.json"))
            self.assertEqual(lines[0]["yue"], "佢喺度。"); self.assertTrue(lines[0]["zh"].startswith("他在"))
            self.assertEqual(lines[0]["jp"], "keoi5 hai2 dou6。")
            self.assertEqual(lines[0]["zh"], "他在这里")

    def test_missing_or_blank_official_track(self):
        with TemporaryDirectory() as tmp:
            work = Path(tmp)
            (work / "playlist.tsv").write_text(f"1\t{VID}\t1300\n", encoding="utf-8")
            save(str(work / "subs" / f"{VID}.yue.json3"), json3([(0, 1000, "我畫咗粒星。")], proofread={}))
            output = work / "gen" / "EP01.lines.json"
            expected = {"written": 0, "skipped": 0, "missing": 1, "unproofread": 0}
            self.assertEqual(self._run(tmp), expected)
            self.assertFalse(output.exists())

            output.write_bytes(b'[{"i": 42}]')
            save(str(work / "subs" / f"{VID}.zh-HK.json3"), json3([(0, 1000, " ")]))
            self.assertEqual(self._run(tmp), expected)
            self.assertEqual(output.read_bytes(), b'[{"i": 42}]')

    def _run(self, tmp):
        with patch.object(sys, "argv", ["ingest_youtube_json3.py", SHOW, tmp, "--force"]), patch("builtins.print") as out:
            ingest_youtube_json3.main()
        return json.loads(out.call_args_list[-1].args[0])


ASR = [(1000, 1500, "佢系度噶"), (3000, 1000, "<|Laughter|>"), (5000, 800, "你好唔好"), (7000, 900, "我哋走啦")]
ZHHK = [(900, 1800, "他在這裡"), (4900, 1000, "你好嗎？"), (6900, 1100, "我們走吧")]


class Proofread(unittest.TestCase):
    def work(self, tmp):
        os.makedirs(os.path.join(tmp, "subs"))
        with open(os.path.join(tmp, "playlist.tsv"), "w", encoding="utf-8") as f: f.write(f"1\t{VID}\t1300\n")
        p = proofread_zh.paths(tmp, VID, "yue")
        save(p["asr"], json3(ASR, source="SenseVoiceSmall yue + fsmn-vad")); save(p["ref"], json3(ZHHK))
        return p

    def test_profile_and_paths(self):
        self.assertEqual(proofread_zh.profile(cfg(SHOW))["flag"], "yueAsr")
        self.assertEqual(proofread_zh.profile(cfg("huan-le-song"))["flag"], "zhAsr")
        self.assertIsNone(proofread_zh.profile(cfg("dou-ting-hao")))
        p = proofread_zh.paths("/w", VID, "yue")
        self.assertEqual(p["asr"], f"/w/subs/{VID}.yue.asr.json3"); self.assertEqual(p["ref"], f"/w/subs/{VID}.zh-HK.json3")
        self.assertEqual(p["out"], f"/w/subs/{VID}.yue.json3"); self.assertNotIn("en", p)
        self.assertEqual(proofread_zh.paths("/w", VID)["en"], f"/w/subs/{VID}.en.json3")     # zh default unchanged

    def test_prompt_keeps_spoken_cantonese(self):
        s = proofread_zh.system(cfg(SHOW))
        for want in ("粤语口语", "香港繁体字", "不要把“佢唔係”改成“他不是”", "<|Laughter|>", "书面"):
            self.assertIn(want, s)
        self.assertNotIn("简体中文", s)
        u = proofread_zh.user_prompt([{"idx": 0, "start": 1000, "dur": 500, "text": "佢系度"}],
                                     [{"start": 900, "dur": 1800, "text": "他在這裡"}], [], "yue")
        self.assertIn("官方中文字幕（书面语", u); self.assertIn("ASR 粤语台词", u); self.assertNotIn("英文", u)

    def test_episode_with_stubbed_llm(self):
        with TemporaryDirectory() as tmp:
            p = self.work(tmp)
            reply = {"t": [[0, "佢喺度㗎。"], [1, ""], [2, "你好嗎？"], [3, "我哋走啦，" + "好" * 30], [99, "x"]]}
            with patch.object(proofread_zh, "chat_json", return_value=reply) as llm, \
                 patch.object(sys, "argv", ["proofread_zh.py", SHOW, tmp]), patch("builtins.print"):
                proofread_zh.main()
            sysmsg, user = llm.call_args.args[:2]
            self.assertIn("粤语", sysmsg); self.assertIn("他在這裡", user)
            d = load(p["out"])
            self.assertEqual([e["segs"][0]["utf8"] for e in d["events"]], ["佢喺度㗎。", "你好唔好", "我哋走啦"])
            self.assertEqual([e["tStartMs"] for e in d["events"]], [1000, 5000, 7000])
            m = d["proofread"]
            self.assertEqual((m["cues"], m["kept"], m["dropped"], m["changed"], m["rejected"]), (4, 3, 1, 1, 2))
            self.assertEqual(m["zhHkCues"], 3); self.assertNotIn("enCues", m)
            self.assertFalse(os.path.exists(p["partial"]))
            with patch.object(proofread_zh, "chat_json", side_effect=AssertionError("no call")), \
                 patch.object(sys, "argv", ["proofread_zh.py", SHOW, tmp]), patch("builtins.print") as out:
                proofread_zh.main()
            self.assertEqual(json.loads(out.call_args_list[-1].args[0])["skipped"], 1)

    def test_copy_of_official_line_rejected_unless_asr_said_it(self):
        chunk = [{"idx": 0, "text": "佢喺度"}, {"idx": 1, "text": "你好"}]
        fixed, stats = {}, {"rejected": 0}
        proofread_zh.apply(chunk, {"t": [[0, "他在這裡。"], [1, "你好！"]]}, fixed, stats, ["他在這裡", "你好"])
        self.assertEqual(fixed, {1: "你好！"}); self.assertEqual(stats["rejected"], 1)


class Translate(unittest.TestCase):
    def test_prompt_and_rows(self):
        c = cfg(SHOW)
        s = translate_lines.system(c, ["zh", "vi"])
        self.assertIn("香港粤语口语", s); self.assertIn("汉越音", s); self.assertIn("不要留粤语字", s)
        self.assertEqual(translate_lines.line({"i": 2, "yue": "佢喺度", "zh": "他在这里"}, "yue", c), "2: 佢喺度  〔官方中文：他在这里〕")
        self.assertEqual(translate_lines.line({"i": 2, "yue": "佢喺度", "zh": ""}, "yue", c), "2: 佢喺度")
        self.assertIn("〔官方中文：听不见〕", translate_lines.line({"i": 3, "yue": "", "zh": "听不见"}, "yue", c))

    def test_fills_only_missing_fields(self):
        lines = [{"i": 0, "start": 0, "end": 1, "yue": "佢喺度", "jp": "", "zh": "他在这里", "vi": ""},
                 {"i": 1, "start": 1, "end": 2, "yue": "唔係", "jp": "", "zh": "", "vi": ""},
                 {"i": 2, "start": 2, "end": 3, "yue": "", "jp": "", "zh": "听不见", "vi": ""},
                 {"i": 3, "start": 3, "end": 4, "yue": "", "jp": "", "zh": "", "vi": ""}]
        reply = {"t": [[0, "改写", "Anh ấy ở đây"], [1, "不是", "Không phải"], [2, "别的", "Không nghe thấy"], [3, "x", "y"]]}
        with TemporaryDirectory() as tmp:
            save(os.path.join(tmp, "gen", "EP01.lines.json"), lines)
            with patch.object(translate_lines, "episodes", return_value=[{"n": 1, "code": "EP01"}]), \
                 patch.object(translate_lines, "chat_json", return_value=reply) as llm, \
                 patch.object(sys, "argv", ["translate_lines.py", SHOW, tmp]), patch("builtins.print"):
                translate_lines.main()
            got = load(os.path.join(tmp, "gen", "EP01.lines.json"))
        self.assertEqual([(L["zh"], L["vi"]) for L in got],
                         [("他在这里", "Anh ấy ở đây"), ("不是", "Không phải"), ("听不见", "Không nghe thấy"), ("", "")])
        self.assertNotIn("3: ", llm.call_args.args[1])


class Phrases(unittest.TestCase):
    def test_prompt_targets_mandarin_speakers(self):
        s = extract_phrases_multi.system(cfg(SHOW), 15)
        for want in ("粤语", "普通话", "CEFR", "A1", "香港繁体字", '"meaning_zh":"普通话意思"', '"explain_vi"'):
            self.assertIn(want, s)
        self.assertNotIn("HSK", s)
        self.assertEqual(extract_phrases_multi.prompt_line({"i": 1, "yue": "佢喺度", "zh": "他在这里"}, "yue"),
                         "1: 佢喺度  〔官方中文：他在这里〕")

    def test_norm_matches_traditional_substrings(self):
        self.assertEqual(norm("佢喺屋企裏面，D嘢！", False, "yue"), "佢喺屋企裡面d嘢")
        self.assertTrue(matches(norm("屋企裏", False, "yue"), norm("佢喺屋企裡面。", False, "yue"), True))
        self.assertFalse(matches(norm("屋企外", False, "yue"), norm("佢喺屋企裡面。", False, "yue"), True))

    def test_cards_get_jyutping_and_level(self):
        lines = [{"i": 0, "start": 0, "end": 2000, "yue": "你好唔好？", "jp": "", "zh": "你好吗？", "vi": ""},
                 {"i": 1, "start": 2000, "end": 4000, "yue": "佢喺屋企裡面", "jp": "", "zh": "他在家里", "vi": ""}]
        phrases = [{"idx": 0, "phrase": "好唔好", "level": "a1", "meaning_zh": "好不好", "meaning_vi": "có được không",
                    "explain_zh": "正反问", "usage_zh": "例", "explain_vi": "câu hỏi", "usage_vi": "ví dụ"},
                   {"idx": 0, "phrase": "屋企裏", "level": "HSK3"},          # found in line 1 via 裏/裡 folding
                   {"idx": 1, "phrase": "他在家", "level": "A2"}]           # written zh only: dropped
        with TemporaryDirectory() as tmp:
            save(os.path.join(tmp, "gen", "EP01.lines.json"), lines)
            with patch.object(extract_phrases_multi, "episodes", return_value=[{"n": 1, "code": "EP01"}]), \
                 patch.object(extract_phrases_multi, "chat_json", return_value={"phrases": phrases}) as llm, \
                 patch.object(extract_phrases_multi, "phrase_jyutping", side_effect=lambda p, l: f"jp({p}|{l})"), \
                 patch.object(sys, "argv", ["extract_phrases_multi.py", SHOW, tmp]), patch("builtins.print"):
                extract_phrases_multi.main()
            cards = load(os.path.join(tmp, "gen", "EP01.phrases.json"))
        self.assertIn("〔官方中文：你好吗？〕", llm.call_args.args[1])
        self.assertEqual([(c["phrase"], c["line"], c["level"]) for c in cards], [("好唔好", 0, "A1"), ("屋企裏", 1, None)])
        self.assertEqual(cards[0]["jp"], "jp(好唔好|你好唔好？)")
        self.assertNotIn("py", cards[0])
        self.assertEqual(cards[0]["meaning_zh"], "好不好"); self.assertEqual(cards[0]["explain_vi"], "câu hỏi")


class AsrScript(unittest.TestCase):
    def test_imports_without_funasr(self):
        import asr_yue
        self.assertNotIn("funasr", sys.modules); self.assertNotIn("torch", sys.modules)
        self.assertEqual(asr_yue.asr_path("/w", VID), f"/w/subs/{VID}.yue.asr.json3")

    def test_local_model_dir(self):
        import asr_yue
        with TemporaryDirectory() as tmp:
            self.assertIsNone(asr_yue.local_model("iic/SenseVoiceSmall", tmp))
            d = os.path.join(tmp, "models", "iic--SenseVoiceSmall", "snapshots", "master"); os.makedirs(d)
            open(os.path.join(d, "config.yaml"), "w").close()
            self.assertEqual(asr_yue.local_model("iic/SenseVoiceSmall", tmp), d)

    def test_skips_existing_and_missing_audio_without_loading_models(self):
        import asr_yue
        with TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "subs"))
            with open(os.path.join(tmp, "playlist.tsv"), "w", encoding="utf-8") as f: f.write(f"1\t{VID}\t1300\n2\tvidY0000002\t1300\n")
            save(asr_yue.asr_path(tmp, VID), {"events": []})
            with patch.object(asr_yue, "Models", side_effect=AssertionError("no model load")), \
                 patch.object(sys, "argv", ["asr_yue.py", SHOW, tmp]), patch("builtins.print") as out:
                asr_yue.main()
            self.assertEqual(json.loads(out.call_args_list[-1].args[0]), {"written": 0, "skipped": 1, "missing": 1})

    def test_refuses_non_yue_show(self):
        import asr_yue
        with patch.object(sys, "argv", ["asr_yue.py", "huan-le-song", "/nonexistent"]), self.assertRaises(SystemExit):
            asr_yue.main()


if __name__ == "__main__":
    unittest.main()
