"""Offline unit tests for Taiwan Traditional Chinese text-only pipeline and playlist.tsv merge helper."""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

MULTI = Path(__file__).resolve().parents[2] / "pipeline" / "multi"
sys.path.insert(0, str(MULTI))

import common
import extract_phrases_multi
import fetch_playlist_tsv
import ingest_srt
import textmatch
import translate_lines


class TaiwanShowConfig(unittest.TestCase):
    def test_config_registered_and_text_only(self):
        c = common.cfg("wo-men-yu-e-de-ju-li")
        self.assertEqual(c["source"], "text-only")
        self.assertEqual(c["target"], "zh")
        self.assertEqual(c["zhScript"], "zh-Hant-TW")
        self.assertEqual(c["langs"], ["zh", "py", "vi"])
        self.assertEqual(c["translate"], ["vi"])
        self.assertEqual(c["seasonEpisodes"], {1: 10})
        self.assertEqual(c["level"], "HSK")

    def test_prompts_mention_taiwan_traditional_and_han_viet(self):
        c = common.cfg("wo-men-yu-e-de-ju-li")
        tr = translate_lines.system(c, ["vi"])
        self.assertIn("台湾繁体中文", tr)
        self.assertIn("Tống Kiều An", tr)
        ph = extract_phrases_multi.system(c, 15)
        self.assertIn("台湾繁体字", ph)
        self.assertIn("HSK", ph)
        self.assertIn("大陆", ph)


class TraditionalChineseSrtAndMatching(unittest.TestCase):
    SRT_TEXT = """1
00:00:01,000 --> 00:00:03,500
{\\an8}（新聞播報聲）品味新聞台報道：
「這就是我們與惡的距離！」

2
00:00:04,000 --> 00:00:06,000
他患的是思覺失調症（嘆氣）[音樂]。
"""

    def _read_encoded(self, encoding):
        with TemporaryDirectory() as tmp:
            p = Path(tmp) / "S01E01.zh.srt"
            p.write_bytes(self.SRT_TEXT.encode(encoding))
            return ingest_srt.read_srt(str(p), "zh")

    def test_utf8_utf16_big5_preserve_traditional_and_strip_notes(self):
        for enc in ("utf-8-sig", "utf-16", "big5"):
            with self.subTest(encoding=enc):
                cues = self._read_encoded(enc)
                self.assertEqual(len(cues), 2)
                self.assertIn("品味新聞台報道", cues[0]["zh"])
                self.assertNotIn("新聞播報聲", cues[0]["zh"])
                self.assertNotIn("{\\an8}", cues[0]["zh"])
                self.assertIn("思覺失調症", cues[1]["zh"])
                self.assertNotIn("嘆氣", cues[1]["zh"])
                self.assertNotIn("音樂", cues[1]["zh"])

    def test_enrich_line_uses_stub_pinyin(self):
        row = {"i": 0, "start": 1000, "end": 2000, "zh": "思覺失調症"}
        ingest_srt.enrich_line(row, "zh", pinyin_fn=lambda s: f"py:{s}")
        self.assertEqual(row["py"], "py:思覺失調症")

    def test_textmatch_folds_variants_and_traditional_punctuation(self):
        line_norm = textmatch.norm("「臺北市」裡面的問題！", True, "zh")
        key_norm = textmatch.norm("台北市裡面", True, "zh")
        self.assertTrue(textmatch.matches(key_norm, line_norm, True, "zh"))
        self.assertFalse(textmatch.matches(textmatch.norm("完全不同", True, "zh"), line_norm, True, "zh"))


class PlaylistMergeHelper(unittest.TestCase):
    def test_merges_batch_2_deduplicates_and_filters_range(self):
        existing = [(1, "aaaaaaaaaaa", 1300), (40, "bbbbbbbbbbb", 1310)]
        entries = [
            {"playlist_index": 40, "id": "bbbbbbbbbbb", "duration": 1310},
            {"playlist_index": 41, "id": "ccccccccccc", "duration": 1320.4},
            {"playlist_index": 42, "id": "aaaaaaaaaaa", "duration": 1300},  # duplicate videoId
            {"playlist_index": 43, "id": "bad", "duration": 100},           # invalid id
            {"playlist_index": 44, "id": "ddddddddddd", "duration": 1355},
            {"playlist_index": 101, "id": "eeeeeeeeeee", "duration": 1300}, # past end_idx
        ]
        merged, added, invalid = fetch_playlist_tsv.merge_playlist_rows(existing, entries, start_idx=41, end_idx=100)
        self.assertEqual(added, 2)
        self.assertEqual(invalid, 1)
        self.assertEqual(
            merged,
            [
                (1, "aaaaaaaaaaa", 1300),
                (40, "bbbbbbbbbbb", 1310),
                (41, "ccccccccccc", 1320),
                (44, "ddddddddddd", 1355),
            ],
        )

    def test_tsv_round_trip(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "playlist.tsv"
            rows = [(1, "aaaaaaaaaaa", 1200), (41, "ccccccccccc", None)]
            fetch_playlist_tsv.write_tsv(str(path), rows)
            self.assertEqual(fetch_playlist_tsv.parse_tsv(str(path)), rows)


if __name__ == "__main__":
    unittest.main()
