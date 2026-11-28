"""gao-nep-gao-te (youtube-official, vi from our ASR + LLM proofread): config, asr_zh vi profile, vi_text helpers,
proofread_zh vi profile, ingest gate, translation / phrase prompts and diacritic-exact matching.
Offline: the LLM is stubbed, no ASR/ffmpeg/network, files only in temp folders. All Vietnamese text is made up for
these tests (not from any show)."""
import json, os, sys, unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "pipeline" / "multi"))
import asr_zh
import proofread_zh
import vi_text
from common import cfg, episodes, load, save
from build_show_data import srt_pairs
from extract_phrases_multi import system as phrase_prompt, prompt_line, meaning_langs
from textmatch import norm, matches
from translate_lines import system as translation_prompt, line as translation_line

SHOW, VID = "gao-nep-gao-te", "vidV0000001"


def json3(cues, **extra):
    return {"events": [{"tStartMs": s, "dDurationMs": d, "segs": [{"utf8": t}]} for s, d, t in cues], **extra}


def rolling(words_by_cue):
    """Made-up YouTube auto-caption json3: word events with tOffsetMs plus "\\n" append events, durations overlapping."""
    events = [{"tStartMs": 0, "dDurationMs": 99999, "id": 1}]
    for start, words in words_by_cue:
        segs = [{"utf8": w if k == 0 else " " + w, **({"tOffsetMs": 150 * k} if k else {})} for k, w in enumerate(words)]
        events.append({"tStartMs": start, "dDurationMs": 4000, "wWinId": 1, "segs": segs})
        events.append({"tStartMs": start + 1900, "dDurationMs": 1800, "wWinId": 1, "aAppend": 1, "segs": [{"utf8": "\n"}]})
    return {"wireMagic": "pb3", "events": events}


ASR = [(1000, 1500, "con chào má"), (3000, 1000, "bữa nay ăn gì vậy má"), (5000, 800, "Hãy subscribe cho kênh để không bỏ lỡ video"),
       (7000, 900, "dạ"), (9000, 1200, "thôi để mai tính nghen"), (40000, 1000, "hổng sao đâu")]
AUTO = rolling([(900, ["con", "chào", "mà"]), (2900, ["bữa", "nay", "ăn", "gì", "vậy", "má"]), (8900, ["thôi", "để", "mai", "tính", "nghe"]),
                (39900, ["không", "sao", "đâu"])])


class Work:
    def __init__(self, tmp):
        self.dir = tmp
        os.makedirs(os.path.join(tmp, "subs"))
        with open(os.path.join(tmp, "playlist.tsv"), "w", encoding="utf-8") as f: f.write(f"1\t{VID}\t2500\n")
        self.p = proofread_zh.paths(tmp, VID, "vi")
        save(self.p["asr"], json3(ASR, source="faster-whisper large-v3-turbo vi"))
        save(self.p["ref"], AUTO)

    def run(self, *args):
        with patch.object(sys, "argv", ["proofread_zh.py", SHOW, self.dir, *args]): proofread_zh.main()


class Config(unittest.TestCase):
    def test_show(self):
        c = cfg(SHOW)
        self.assertEqual((c["source"], c["target"], c["level"], c["srtPrefix"]), ("youtube-official", "vi", "CEFR", "GaoNepGaoTe"))
        self.assertEqual(c["langs"], ["vi", "zh"]); self.assertNotIn("en", c["langs"])
        self.assertEqual(c["translate"], ["zh"]); self.assertEqual(c["explainLangs"], ["zh"])
        self.assertEqual(c["title"], {"zh": "糯米饭与籼米饭", "vi": "Gạo nếp gạo tẻ", "en": "Sticky Rice, Plain Rice"})
        self.assertTrue(c["viAsr"])
        for other in ("huan-le-song", "kai-xin-su-di", "dou-ting-hao"): self.assertNotIn("viAsr", cfg(other))
        self.assertIn("普通话母语", c["audience"]); self.assertIn("南越", c["audience"])
        for word in ("vầy", "hổng", "dzậy", "ổng", "bả", "nghen", "声调", "量词"): self.assertIn(word, c["audience"])
        self.assertEqual(srt_pairs(c), [("vi", "zh")])
        self.assertEqual(meaning_langs(c), ["zh"])

    def test_episodes_from_playlist(self):
        with TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "playlist.tsv"), "w", encoding="utf-8") as f:
                f.write("1\tvidA\t2521\n2\tvidB\t2641\n")
            eps = episodes(SHOW, tmp)
            self.assertEqual([(e["code"], e["youtubeId"], e["duration"]) for e in eps], [("EP01", "vidA", 2521), ("EP02", "vidB", 2641)])


class Asr(unittest.TestCase):
    def test_profiles(self):
        self.assertIs(asr_zh.profile(cfg(SHOW)), asr_zh.PROFILES["vi"])
        self.assertIs(asr_zh.profile(cfg("huan-le-song")), asr_zh.PROFILES["zh"])
        for other in ("dou-ting-hao", "kai-xin-su-di", "friends"): self.assertIsNone(asr_zh.profile(cfg(other)))
        vi = asr_zh.PROFILES["vi"]
        self.assertEqual(vi["language"], "vi")
        self.assertNotIn("subscribe", vi["prompt"].lower())
        self.assertTrue(any(ch in vi["prompt"] for ch in "ạảãáàơưđ"), "prompt is tone-marked Vietnamese")
        self.assertEqual(asr_zh.asr_path("/w", VID, "vi"), f"/w/subs/{VID}.vi.asr.json3")
        self.assertEqual(asr_zh.asr_path("/w", VID), f"/w/subs/{VID}.zh-Hans.asr.json3", "zh default unchanged")

    def test_segments_to_json3(self):
        segs = [SimpleNamespace(start=1.2344, end=2.5, text=" dạ con biết rồi "), SimpleNamespace(start=3, end=3, text=" ")]
        d = asr_zh.to_json3(segs, "large-v3-turbo", "vi")
        self.assertEqual(d["source"], "faster-whisper large-v3-turbo vi")
        self.assertEqual(d["events"], [{"tStartMs": 1234, "dDurationMs": 1266, "segs": [{"utf8": "dạ con biết rồi"}]}])

    def test_skips_existing_and_missing_audio_without_loading_model(self):
        with TemporaryDirectory() as tmp:
            Work(tmp)
            with open(os.path.join(tmp, "playlist.tsv"), "a", encoding="utf-8") as f: f.write("2\tvidV0000002\t2500\n")
            with patch.object(sys, "argv", ["asr_zh.py", SHOW, tmp]), patch("builtins.print") as out:
                asr_zh.main()                     # EP01 has ASR, EP02 has no audio: faster_whisper never imported
            self.assertEqual(json.loads(out.call_args_list[-1].args[0]), {"written": 0, "skipped": 1, "missing": 1})


class AutoCaptions(unittest.TestCase):
    def test_rolling_events_become_clean_cues(self):
        cues = vi_text.auto_caption_cues(AUTO)
        self.assertEqual([c["text"] for c in cues], ["con chào mà", "bữa nay ăn gì vậy má", "thôi để mai tính nghe", "không sao đâu"])
        self.assertEqual([c["start"] for c in cues], [900, 2900, 8900, 39900])
        for a, b in zip(cues, cues[1:]): self.assertLessEqual(a["start"] + a["dur"], b["start"], "no rolling overlap")
        self.assertEqual(cues[-1]["dur"], 4000)

    def test_repeats_and_cap(self):
        d = json3([(0, 3000, "ba về rồi"), (1000, 3000, "ba về rồi"), (2000, 3000, "về rồi đó con"),
                   (3000, 60000, "dạ"), (90000, 2000, "dạ")])
        cues = vi_text.auto_caption_cues(d)
        self.assertEqual([c["text"] for c in cues], ["ba về rồi", "đó con", "dạ", "dạ"])
        self.assertEqual(cues[0]["dur"], 2000, "an exact repeat extends the previous cue")
        self.assertEqual(cues[2]["dur"], vi_text.MAX_CUE_MS, "a cue before a long silence is capped")
        self.assertEqual(vi_text.auto_caption_cues({}), []); self.assertEqual(vi_text.auto_caption_cues(None), [])

    def test_boilerplate(self):
        for text in ("Hãy subscribe cho kênh để không bỏ lỡ những video hấp dẫn", "Hãy đăng ký kênh để ủng hộ nha",
                     "Cảm ơn các bạn đã theo dõi", "Hẹn gặp lại các bạn trong những video tiếp theo", "SUBSCRIBE"):
            self.assertTrue(vi_text.is_boilerplate(text), text)
        for text in ("", "Mai đi đăng ký kết hôn nghen", "Cảm ơn má", "con theo dõi chị hoài à"):
            self.assertFalse(vi_text.is_boilerplate(text), text)


class Matching(unittest.TestCase):
    def test_diacritic_exact_but_case_space_punctuation_tolerant(self):
        n = lambda s: norm(s, False, "vi")
        self.assertEqual(n("  Vậy HẢ?!  "), "vậy hả")
        self.assertEqual(n("Đi đâu…vậy"), "đi đâu vậy")
        self.assertEqual(n("hoà thuận"), n("hòa thuận")); self.assertEqual(n("Thuỷ"), n("thủy")); self.assertEqual(n("khoẻ"), n("khỏe"))
        self.assertEqual(n("hoàn"), "hoàn")
        for a, b in (("má", "mà"), ("ma", "mạ"), ("đi", "di"), ("ăn", "an"), ("hổng", "hông"), ("vầy", "vậy")):
            self.assertNotEqual(n(a), n(b), (a, b))
        line = n("Bữa nay ăn gì vậy, má?")
        self.assertTrue(matches(n("ăn gì vậy"), line, False, "vi"))
        self.assertTrue(matches(n("Bữa nay"), line, False, "vi"))
        self.assertFalse(matches(n("an gi vay"), line, False, "vi"), "no accent folding")
        self.assertFalse(matches(n("ay"), line, False, "vi"), "whole syllables only")
        self.assertFalse(matches(n("ma"), line, False, "vi"))
        self.assertFalse(matches("", line, False, "vi"))


class Proofread(unittest.TestCase):
    def test_vi_profile_context_rules_and_boilerplate(self):
        calls, systems = [], []
        def fake(system, user, temperature=0.2, **kw):
            systems.append(system); calls.append(user)
            return {"t": [[0, "Con chào má."], [4, "Thôi, để mai tính nghen."], [5, "Hổng sao đâu."]]}   # keeps idx 2 as is
        with TemporaryDirectory() as tmp:
            w = Work(tmp)
            self.assertEqual(w.p["out"], os.path.join(tmp, "subs", f"{VID}.vi.json3"))
            with patch.object(proofread_zh, "chat_json", side_effect=fake):
                w.run()
            out = load(w.p["out"])
            self.assertEqual([(e["tStartMs"], e["segs"][0]["utf8"]) for e in out["events"]], [
                (1000, "Con chào má."), (3000, "bữa nay ăn gì vậy má"), (7000, "dạ"),
                (9000, "Thôi, để mai tính nghen."), (40000, "Hổng sao đâu.")])
            meta = out["proofread"]
            self.assertEqual({k: meta[k] for k in ("cues", "kept", "changed", "dropped", "autoCues")},
                             {"cues": 6, "kept": 5, "changed": 3, "dropped": 1, "autoCues": 4})
            sysmsg, user = systems[0], calls[0]
            for word in ("miền Nam", "vầy", "hổng", "nghen", "KHÔNG chuẩn hóa", "subscribe", "Hân"): self.assertIn(word, sysmsg)
            self.assertIn("Phụ đề tự động YouTube", user)
            self.assertIn("bữa nay ăn gì vậy má", user)                    # deduplicated auto caption as context
            self.assertNotIn("\n\n\n", user)
            self.assertIn("0 [00:01] con chào má", user)
            with patch.object(proofread_zh, "chat_json", side_effect=AssertionError("no call expected")):
                w.run()                                                    # idempotent for the same ASR

    def test_ingest_only_proofread_vi(self):
        try:
            import ingest_youtube_json3 as m
        except SystemExit:
            self.skipTest("pypinyin not installed (use /home/box/venvs/ytdlp/bin/python)")
        def ingest(tmp):
            with patch.object(sys, "argv", ["ingest_youtube_json3.py", SHOW, tmp, "--force"]), patch("builtins.print") as out:
                m.main()
            return json.loads(out.call_args_list[-1].args[0])
        with TemporaryDirectory() as tmp:
            w = Work(tmp)
            lines = os.path.join(tmp, "gen", "EP01.lines.json")
            self.assertEqual(ingest(tmp), {"written": 0, "skipped": 0, "missing": 0, "unproofread": 1})
            save(w.p["out"], AUTO)                                         # auto captions in the output slot: still refused
            self.assertEqual(ingest(tmp)["unproofread"], 1); self.assertFalse(os.path.exists(lines))
            with patch.object(proofread_zh, "chat_json", return_value={"t": []}):
                w.run()
            self.assertEqual(ingest(tmp), {"written": 1, "skipped": 0, "missing": 0, "unproofread": 0})
            got = load(lines)
            self.assertEqual([L["vi"] for L in got], ["con chào má", "bữa nay ăn gì vậy má", "dạ", "thôi để mai tính nghen", "hổng sao đâu"])
            self.assertEqual([L["i"] for L in got], list(range(5)))
            self.assertEqual(set(got[0]), {"i", "start", "end", "vi", "zh"}); self.assertTrue(all(L["zh"] == "" for L in got))
            self.assertEqual((got[0]["start"], got[0]["end"]), (1000, 2500))


class Prompts(unittest.TestCase):
    def test_translation(self):
        c = cfg(SHOW)
        prompt = translation_prompt(c, ["zh"])
        self.assertIn("越南语（南越口语）", prompt); self.assertIn("Gạo nếp gạo tẻ", prompt)
        self.assertIn("保留越南语原名", prompt); self.assertNotIn("汉越音", prompt); self.assertNotIn("英文原名", prompt)
        self.assertIn('[[行号, "zh"]', prompt)
        self.assertEqual(translation_line({"i": 2, "vi": "dạ", "zh": ""}, "vi", c), "2: dạ")

    def test_phrases(self):
        c = cfg(SHOW)
        prompt = phrase_prompt(c, 15)
        for word in ("越南语", "声调", "北部说法", "CEFR", "nghen", '"meaning_zh"', '"explain_zh"', '"usage_zh"'): self.assertIn(word, prompt)
        for absent in ('"explain_vi"', '"meaning_vi"', '"reading"', "HSK"): self.assertNotIn(absent, prompt)
        self.assertEqual(prompt_line({"i": 1, "vi": "dạ", "zh": "嗯"}, "vi"), "1: dạ  〔中文：嗯〕")
        self.assertEqual(prompt_line({"i": 1, "vi": "dạ", "zh": ""}, "vi"), "1: dạ")

    def test_phrase_cards_match_and_drop(self):
        import extract_phrases_multi as m
        lines = [{"i": 0, "start": 1000, "end": 2500, "vi": "Bữa nay ăn gì vậy, má?", "zh": "今天吃什么呀，妈？"},
                 {"i": 1, "start": 3000, "end": 4000, "vi": "Thôi để mai tính nghen.", "zh": "算了，明天再说吧。"}]
        reply = {"phrases": [
            {"idx": 0, "phrase": "ăn gì vậy", "level": "a1", "meaning_zh": "吃什么", "explain_zh": "问吃什么。", "usage_zh": "例句。",
             "meaning_vi": "x", "reading": "x"},
            {"idx": 0, "phrase": "Để mai tính NGHEN", "level": "B1", "meaning_zh": "明天再说吧"},   # found on line 1
            {"idx": 1, "phrase": "an gi vay", "level": "A1"},                                       # no diacritics: dropped
            {"idx": 1, "phrase": "ăn gì vậy!", "level": "A1"},                                      # duplicate: dropped
        ]}
        with TemporaryDirectory() as tmp:
            Work(tmp); save(os.path.join(tmp, "gen", "EP01.lines.json"), lines)
            with patch.object(sys, "argv", ["extract_phrases_multi.py", SHOW, tmp]), patch.object(m, "chat_json", return_value=reply), \
                    patch("builtins.print"):
                m.main()
            cards = load(os.path.join(tmp, "gen", "EP01.phrases.json"))
        self.assertEqual([(p["phrase"], p["line"], p["level"]) for p in cards], [("ăn gì vậy", 0, "A1"), ("Để mai tính NGHEN", 1, "B1")])
        for p in cards:
            for absent in ("py", "jp", "reading", "meaning_vi", "explain_vi", "usage_vi"): self.assertNotIn(absent, p)
        self.assertEqual(cards[0]["meaning_zh"], "吃什么"); self.assertEqual(cards[1]["start"], 3000)


if __name__ == "__main__":
    unittest.main()
