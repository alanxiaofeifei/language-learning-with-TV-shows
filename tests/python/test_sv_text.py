"""sv_text: SenseVoice tag stripping, VAD merge, cue split, json3. Stdlib only (no funasr); made-up text."""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "pipeline" / "multi"))
from sv_text import (YUE_PARTICLES, ZH_PARTICLES, merge_vad, speech_text, split_segment, strip_tags, to_json3)


class Tags(unittest.TestCase):
    def test_strip_tags(self):
        self.assertEqual(strip_tags("<|zh|><|NEUTRAL|><|Speech|><|withitn|>你好。"),
                         ("你好。", ["zh", "NEUTRAL", "Speech", "withitn"]))
        self.assertEqual(strip_tags(None), ("", []))
        self.assertEqual(strip_tags("<|zh|>  我们 \n 走吧 "), ("我们 走吧", ["zh"]))

    def test_events_and_punctuation_only_dropped(self):
        for raw in ("<|zh|><|NEUTRAL|><|BGM|><|withitn|>", "<|nospeech|><|Laughter|>", "<|zh|><|Applause|>。", "", "…？"):
            self.assertEqual(speech_text(raw), "", raw)
        self.assertEqual(speech_text("<|zh|><|HAPPY|><|Laughter|><|withitn|>哈哈，好的。"), "哈哈，好的。")


class Vad(unittest.TestCase):
    def test_merge(self):
        # short neighbour within the gap is merged; long phrases with a pause stay apart; bad/unsorted input handled
        self.assertEqual(merge_vad([[3000, 5000], [0, 500], [600, 2500], [5100, 7000], [8000, 8000]]),
                         [[0, 2500], [3000, 5000], [5100, 7000]])
        self.assertEqual(merge_vad([[0, 1000], [1100, 1500]]), [[0, 1500]])
        self.assertEqual(merge_vad([[0, 5500], [5600, 6500]]), [[0, 5500], [5600, 6500]])    # would exceed max_ms
        self.assertEqual(merge_vad([]), [])


class Split(unittest.TestCase):
    def test_sentences_and_time_by_chars(self):
        out = split_segment(1000, 3000, "你好啊。今天开会吗？")          # 3 : 5 characters
        self.assertEqual(out, [(1000, 1750, "你好啊。"), (1750, 3000, "今天开会吗？")])

    def test_commas_joined_and_trailing_comma_dropped(self):
        self.assertEqual(split_segment(0, 2000, "好的，我们走，"), [(0, 2000, "好的，我们走")])
        self.assertEqual(split_segment(0, 1000, ""), [])
        self.assertEqual(split_segment(0, 1000, "，。"), [])
        self.assertEqual(split_segment(500, 400, "嗯"), [(500, 500, "嗯")])                  # end < beg clamped

    def test_long_unpunctuated_cut_after_particle_and_never_inside_latin(self):
        text = "我们明天早上一起去公司开会吧然后中午再去吃饭好不好"
        out = split_segment(0, 12000, text)
        self.assertEqual(len(out), 2); self.assertTrue(all(e - s <= 8000 for s, e, _ in out))
        self.assertEqual("".join(t for _, _, t in out), text); self.assertTrue(out[0][2].endswith("吧"))
        self.assertEqual(out[0][1], out[1][0])
        out = split_segment(0, 9000, "我住在二二零二号楼ABCD在那边呢你过来")
        self.assertFalse(any(t.endswith(("A", "B", "C")) for _, _, t in out))
        self.assertIn("ABCD", "".join(t for _, _, t in out))

    def test_particles_parameter(self):
        self.assertIn("吧", ZH_PARTICLES); self.assertIn("嘅", YUE_PARTICLES)
        text = "佢哋今日返工嘅聽日又唔使返去咁我哋去飲茶"
        out = split_segment(0, 12000, text, particles=YUE_PARTICLES)
        self.assertTrue(out[0][2].endswith("嘅")); self.assertEqual("".join(t for _, _, t in out), text)


class Json3(unittest.TestCase):
    def test_build(self):
        d = to_json3([(1000, 3000, "<|zh|><|NEUTRAL|><|Speech|><|withitn|>你好啊。今天开会吗？"),
                      (4000, 5000, "<|zh|><|BGM|>"), (6000, 6800, "好的")], "SenseVoiceSmall zh + fsmn-vad")
        self.assertEqual(d, {"source": "SenseVoiceSmall zh + fsmn-vad", "events": [
            {"tStartMs": 1000, "dDurationMs": 750, "segs": [{"utf8": "你好啊。"}]},
            {"tStartMs": 1750, "dDurationMs": 1250, "segs": [{"utf8": "今天开会吗？"}]},
            {"tStartMs": 6000, "dDurationMs": 800, "segs": [{"utf8": "好的"}]}]})
        self.assertEqual(to_json3([], "x"), {"events": [], "source": "x"})


if __name__ == "__main__":
    unittest.main()
