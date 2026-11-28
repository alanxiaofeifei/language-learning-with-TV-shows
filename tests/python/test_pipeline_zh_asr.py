"""huan-le-song (youtube-official, zh from our ASR + LLM proofread): config, asr_zh, proofread_zh, ingest gate.
Offline: the LLM is stubbed, no network, files only in temp folders. Text is synthetic (not from any show)."""
import json, os, sys, unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "pipeline" / "multi"))
import asr_sensevoice
import asr_zh
import proofread_zh
from common import cfg, load, save
from extract_phrases_multi import system as phrase_prompt
from translate_lines import system as translation_prompt, line as translation_line

SHOW, VID = "huan-le-song", "vidA0000001"


def json3(cues, **extra):
    return {"events": [{"tStartMs": s, "dDurationMs": d, "segs": [{"utf8": t}]} for s, d, t in cues], **extra}


ASR = [(1000, 1500, "你好啊安迪"), (3000, 1000, "今天开会吗"), (5000, 800, "abc xyz"), (7000, 900, "好的"),
       (9000, 1200, "我们走吧"), (40000, 1000, "明天见")]
EN = [(900, 1800, "Hello, Andy."), (2900, 1200, "Is there a meeting today?"), (40100, 900, "See you tomorrow.")]


class Work:
    def __init__(self, tmp):
        self.dir = tmp
        os.makedirs(os.path.join(tmp, "subs"))
        with open(os.path.join(tmp, "playlist.tsv"), "w", encoding="utf-8") as f: f.write(f"01\t{VID}\t2600\n")
        self.p = proofread_zh.paths(tmp, VID)
        save(self.p["asr"], json3(ASR, source="faster-whisper large-v3-turbo zh"))
        save(self.p["en"], json3(EN))

    def run(self, *args):
        with patch.object(sys, "argv", ["proofread_zh.py", SHOW, self.dir, *args]): proofread_zh.main()


class Config(unittest.TestCase):
    def test_show(self):
        c = cfg(SHOW)
        self.assertEqual((c["source"], c["target"], c["level"], c["srtPrefix"]), ("youtube-official", "zh", "HSK", "HuanLeSong"))
        self.assertEqual(c["langs"], ["zh", "py", "vi", "en"])
        self.assertEqual(c["translate"], ["vi"]); self.assertEqual(c["explainLangs"], ["zh", "vi"])
        self.assertEqual(c["title"], {"zh": "欢乐颂", "en": "Ode to Joy"})
        self.assertTrue(c["zhAsr"]); self.assertNotIn("zhAsr", cfg("dou-ting-hao"))
        self.assertIn("越南语母语", c["audience"]); self.assertIn("HSK", c["audience"])
        for field in ("meaning", "explain", "usage"):
            self.assertIn(f'"{field}_vi"', phrase_prompt(c, 15))

    def test_translation_prompt_for_chinese_source(self):
        c = cfg(SHOW)
        prompt = translation_prompt(c, ["vi"])
        self.assertIn("把每行中文字幕译成", prompt); self.assertIn("汉越音", prompt); self.assertIn("Ode to Joy", prompt)
        self.assertNotIn("人名保留英文原名", prompt)
        self.assertEqual(translation_line({"i": 3, "zh": "好的", "en": "OK."}, "zh", c), "3: 好的  〔英文：OK.〕")
        self.assertEqual(translation_line({"i": 3, "zh": "好的", "en": ""}, "zh", c), "3: 好的")
        friends = cfg("friends")       # other sources unchanged
        self.assertEqual(translation_line({"i": 1, "en": "Hi", "zh": "你好"}, "en", friends), "1: Hi")
        self.assertIn("人名保留英文原名", translation_prompt(friends, ["zh", "vi"]))


class Asr(unittest.TestCase):
    def test_segments_to_json3(self):
        segs = [SimpleNamespace(start=1.2344, end=2.5, text=" 你好 "), SimpleNamespace(start=3, end=3, text="  "),
                SimpleNamespace(start=4.0, end=3.9, text="嗯")]
        d = asr_zh.to_json3(segs, "large-v3-turbo")
        self.assertEqual(d["source"], "faster-whisper large-v3-turbo zh")
        self.assertEqual(d["events"], [{"tStartMs": 1234, "dDurationMs": 1266, "segs": [{"utf8": "你好"}]},
                                       {"tStartMs": 4000, "dDurationMs": 0, "segs": [{"utf8": "嗯"}]}])

    def test_skips_existing_and_missing_audio_without_loading_model(self):
        with TemporaryDirectory() as tmp:
            w = Work(tmp)
            with open(os.path.join(tmp, "playlist.tsv"), "a", encoding="utf-8") as f: f.write("02\tvidB0000002\t2600\n")
            with patch.object(sys, "argv", ["asr_zh.py", SHOW, tmp, "--allow-whisper"]), patch("builtins.print") as out:
                asr_zh.main()                     # EP01 has ASR, EP02 has no audio: faster_whisper never imported
            self.assertEqual(json.loads(out.call_args_list[-1].args[0]), {"written": 0, "skipped": 1, "missing": 1})
            self.assertEqual(load(w.p["asr"])["events"][0]["segs"][0]["utf8"], "你好啊安迪")

    def test_refuses_non_asr_show(self):
        with patch.object(sys, "argv", ["asr_zh.py", "dou-ting-hao", "/nonexistent"]), self.assertRaises(SystemExit):
            asr_zh.main()

    def test_whisper_refused_for_sensevoice_show(self):
        self.assertEqual(cfg(SHOW)["asr"], "sensevoice")
        with patch.object(sys, "argv", ["asr_zh.py", SHOW, "/nonexistent"]), self.assertRaises(SystemExit) as cm:
            asr_zh.main()
        self.assertIn("asr_sensevoice.py", str(cm.exception.code))


class SenseVoice(unittest.TestCase):
    def test_same_output_path_and_skip_logic_without_loading_models(self):
        self.assertEqual(asr_sensevoice.asr_path("/w", VID), os.path.join("/w", "subs", f"{VID}.zh-Hans.asr.json3"))
        self.assertEqual(asr_sensevoice.asr_path("/w", VID), proofread_zh.paths("/w", VID)["asr"])
        with TemporaryDirectory() as tmp:
            w = Work(tmp)
            with open(os.path.join(tmp, "playlist.tsv"), "a", encoding="utf-8") as f: f.write("02\tvidB0000002\t2600\n")
            with patch.object(sys, "argv", ["asr_sensevoice.py", SHOW, tmp]), patch("builtins.print") as out, \
                    patch.object(asr_sensevoice, "Models", side_effect=AssertionError("no model load expected")):
                asr_sensevoice.main()
            self.assertEqual(json.loads(out.call_args_list[-1].args[0]), {"written": 0, "skipped": 1, "missing": 1})

    def test_writes_json3_with_stub_models(self):
        class Fake:
            def __init__(self, threads): pass
            def transcribe(self, wav, batch):
                return [(1000, 3000, "你好，安迪。今天开会吗？"), (5000, 6000, "好的")]
        with TemporaryDirectory() as tmp:
            w = Work(tmp); os.remove(w.p["asr"])
            os.makedirs(os.path.join(tmp, "audio")); open(asr_sensevoice.audio_path(tmp, VID), "wb").close()
            with patch.object(sys, "argv", ["asr_sensevoice.py", SHOW, tmp, "--threads", "2"]), patch("builtins.print") as out, \
                    patch.object(asr_sensevoice, "Models", Fake), patch.object(asr_sensevoice, "decode", return_value=None):
                asr_sensevoice.main()
            self.assertEqual(json.loads(out.call_args_list[-1].args[0]), {"written": 1, "skipped": 0, "missing": 0})
            d = load(w.p["asr"])
            self.assertEqual(d["source"], "SenseVoiceSmall zh + fsmn-vad")
            self.assertEqual([e["segs"][0]["utf8"] for e in d["events"]], ["你好，安迪。", "今天开会吗？", "好的"])
            self.assertEqual([c["text"] for c in proofread_zh.read_cues(w.p["asr"])], ["你好，安迪。", "今天开会吗？", "好的"])

    def test_refuses_non_asr_show_and_bad_batch(self):
        for argv in (["x", "dou-ting-hao", "/nonexistent"], ["x", SHOW, "/nonexistent", "--batch", "0"]):
            with patch.object(sys, "argv", argv), self.assertRaises(SystemExit), patch("sys.stderr"):
                asr_sensevoice.main()

    def test_to_simplified_and_local_model(self):
        class T2S:
            def convert(self, t): return t.replace("們", "们").replace("開會", "开会")
        self.assertEqual(asr_sensevoice.to_simplified("我們開會", T2S()), "我们开会")
        self.assertEqual(asr_sensevoice.to_simplified("", T2S()), "")
        with TemporaryDirectory() as tmp:
            self.assertIsNone(asr_sensevoice.local_model("iic/SenseVoiceSmall", tmp))
            d = os.path.join(tmp, "models", "iic--SenseVoiceSmall", "snapshots", "master"); os.makedirs(d)
            open(os.path.join(d, "config.yaml"), "w").close()
            self.assertEqual(asr_sensevoice.local_model("iic/SenseVoiceSmall", tmp), d)


class Proofread(unittest.TestCase):
    def reply(self, calls, answers):
        def fake(system, user, temperature=0.2, **kw):
            calls.append(user)
            a = answers[len(calls) - 1]
            if isinstance(a, Exception): raise a
            return a
        return fake

    def test_keeps_count_order_timing_and_merges_replies(self):
        answers = [
            {"t": [[0, "你好啊，安迪。"], [2, ""], [99, "不在本批"], ["x", "坏行"], [1, 5], "junk"]},
            {"t": [[3, "好" * 40], [4, "我们走吧。"], [0, "跨批的改动无效"]]},
        ]
        calls = []
        with TemporaryDirectory() as tmp:
            w = Work(tmp)
            save(w.p["out"], json3([(1000, 1500, "")]))          # blank official zh track: must be replaced
            with patch.object(proofread_zh, "chat_json", side_effect=self.reply(calls, answers + [{"t": []}])):
                w.run("--batch", "3")
            out = load(w.p["out"])
            self.assertEqual(len(calls), 2)
            self.assertEqual([(e["tStartMs"], e["dDurationMs"], e["segs"][0]["utf8"]) for e in out["events"]], [
                (1000, 1500, "你好啊，安迪。"), (3000, 1000, "今天开会吗"),      # idx 1 had a non-string reply
                (7000, 900, "好的"),                                             # too-long reply rejected
                (9000, 1200, "我们走吧。"), (40000, 1000, "明天见"),
            ])
            meta = out["proofread"]
            self.assertEqual({k: meta[k] for k in ("cues", "kept", "changed", "dropped", "rejected", "enCues")},
                             {"cues": 6, "kept": 5, "changed": 2, "dropped": 1, "rejected": 1, "enCues": 3})
            self.assertEqual(meta["asrSha1"], proofread_zh.sha1(w.p["asr"]))
            self.assertFalse(os.path.exists(w.p["partial"]))
            # English context: only cues overlapping the batch span (± pad); batch 2 gets the earlier lines as context.
            self.assertIn("Hello, Andy.", calls[0]); self.assertNotIn("See you tomorrow.", calls[0])
            self.assertIn("See you tomorrow.", calls[1]); self.assertIn("上文", calls[1]); self.assertIn("你好啊，安迪。", calls[1])
            self.assertIn("0 [00:01] 你好啊安迪", calls[0])
            # Idempotent: same ASR -> no LLM calls; changed ASR -> redone.
            with patch.object(proofread_zh, "chat_json", side_effect=AssertionError("no call expected")):
                w.run("--batch", "3")
            save(w.p["asr"], json3(ASR[:2]))
            with patch.object(proofread_zh, "chat_json", return_value={"t": []}) as again:
                w.run("--batch", "3")
            self.assertEqual(again.call_count, 1); self.assertEqual(load(w.p["out"])["proofread"]["cues"], 2)

    def test_resumes_after_interruption(self):
        calls = []
        with TemporaryDirectory() as tmp:
            w = Work(tmp)
            with patch.object(proofread_zh, "chat_json", side_effect=self.reply(calls, [{"t": [[0, "你好啊，安迪！"]]}, RuntimeError("cut")])):
                with self.assertRaises(RuntimeError): w.run("--batch", "3")
            self.assertFalse(os.path.exists(w.p["out"]))
            self.assertEqual(load(w.p["partial"])["next"], 3)
            calls2 = []
            with patch.object(proofread_zh, "chat_json", side_effect=self.reply(calls2, [{"t": [[5, "明天见！"]]}])):
                w.run("--batch", "3")
            self.assertEqual(len(calls2), 1); self.assertIn("3 [00:07] 好的", calls2[0]); self.assertNotIn("0 [00:01]", calls2[0])
            texts = [e["segs"][0]["utf8"] for e in load(w.p["out"])["events"]]
            self.assertEqual(texts[0], "你好啊，安迪！"); self.assertEqual(texts[-1], "明天见！"); self.assertEqual(len(texts), 6)

    def test_malformed_reply_is_retried_then_fails_without_advancing(self):
        calls = []
        bad = [{"error": "rate limited"}, {"t": "not a list"}, None]
        with TemporaryDirectory() as tmp:
            w = Work(tmp)
            # batch 1 ok; batch 2 gets three malformed replies -> run stops, checkpoint stays at batch 2
            with patch.object(proofread_zh, "chat_json", side_effect=self.reply(calls, [{"t": [[0, "你好啊，安迪。"]]}] + bad)):
                with self.assertRaises(RuntimeError): w.run("--batch", "3")
            self.assertEqual(len(calls), 4); self.assertEqual(calls[1], calls[3])       # same batch retried
            self.assertFalse(os.path.exists(w.p["out"]))
            part = load(w.p["partial"])
            self.assertEqual(part["next"], 3); self.assertEqual(part["fixed"], {"0": "你好啊，安迪。"})
            # resume: one malformed reply then a valid one -> episode finished, earlier fix kept
            calls2 = []
            with patch.object(proofread_zh, "chat_json",
                              side_effect=self.reply(calls2, [{"error": "x"}, {"t": [[4, "我们走吧。"]]}])):
                w.run("--batch", "3")
            self.assertEqual(len(calls2), 2); self.assertIn("3 [00:07] 好的", calls2[0])
            texts = [e["segs"][0]["utf8"] for e in load(w.p["out"])["events"]]
            self.assertEqual(texts[0], "你好啊，安迪。"); self.assertEqual(texts[4], "我们走吧。")
            self.assertFalse(os.path.exists(w.p["partial"]))

    def test_apply_rejects_reply_without_t_list(self):
        chunk = [{"idx": 0, "start": 0, "dur": 1, "text": "好的"}]
        for bad in ({"error": "x"}, {"t": None}, {"t": {"0": "好"}}, [], None, "t"):
            fixed = {}
            with self.assertRaisesRegex(proofread_zh.BadReply, "^malformed reply$"):
                proofread_zh.apply(chunk, bad, fixed, {"rejected": 0})
            self.assertEqual(fixed, {})
        fixed = {}; proofread_zh.apply(chunk, {"t": []}, fixed, {"rejected": 0}); self.assertEqual(fixed, {})

    def test_missing_asr_and_non_asr_show(self):
        with TemporaryDirectory() as tmp:
            w = Work(tmp); os.remove(w.p["asr"])
            with patch.object(proofread_zh, "chat_json", side_effect=AssertionError("no call")), patch("builtins.print") as out:
                w.run()
            self.assertEqual(json.loads(out.call_args_list[-1].args[0]), {"written": 0, "skipped": 0, "missing": 1})
        with patch.object(sys, "argv", ["proofread_zh.py", "dou-ting-hao", "/nonexistent"]), self.assertRaises(SystemExit):
            proofread_zh.main()


class IngestGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import pypinyin  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("pypinyin not installed (use /home/box/venvs/ytdlp/bin/python)")
        import ingest_youtube_json3 as m
        cls.m = m

    def ingest(self, tmp):
        with patch.object(sys, "argv", ["ingest_youtube_json3.py", SHOW, tmp, "--force"]), patch("builtins.print") as out:
            self.m.main()
        return json.loads(out.call_args_list[-1].args[0])

    def test_only_proofread_zh_is_ingested(self):
        with TemporaryDirectory() as tmp:
            w = Work(tmp)
            lines = os.path.join(tmp, "gen", "EP01.lines.json")
            self.assertEqual(self.ingest(tmp), {"written": 0, "skipped": 0, "missing": 0, "unproofread": 1})
            save(w.p["out"], json3([(1000, 1500, "")]))                  # blank official track
            self.assertFalse(self.m.is_proofread(w.p["out"]))
            self.assertEqual(self.ingest(tmp)["unproofread"], 1); self.assertFalse(os.path.exists(lines))
            with patch.object(proofread_zh, "chat_json", return_value={"t": [[2, ""]]}):
                w.run()
            self.assertTrue(self.m.is_proofread(w.p["out"]))
            self.assertEqual(self.ingest(tmp), {"written": 1, "skipped": 0, "missing": 0, "unproofread": 0})
            got = load(lines)
            self.assertEqual([L["zh"] for L in got], ["你好啊安迪", "今天开会吗", "好的", "我们走吧", "明天见"])
            self.assertEqual(got[0]["en"], "Hello, Andy."); self.assertEqual(got[-1]["en"], "See you tomorrow.")
            self.assertTrue(all(L["vi"] == "" for L in got)); self.assertEqual(got[0]["py"].split()[0], "nǐ")


if __name__ == "__main__":
    unittest.main()
