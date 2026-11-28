"""Mandarin ASR (SenseVoiceSmall + fsmn-vad, FunASR) of the official audio -> subs/<id>.zh-Hans.asr.json3.

Usage (funasr venv, NOT the ytdlp one):
  OMP_NUM_THREADS=4 /home/box/venvs/funasr/bin/python pipeline/multi/asr_sensevoice.py SHOW_ID WORKDIR
      [--only EP01,EP02|1-5] [--threads 4] [--batch 16] [--wait] [--force]
For zhAsr shows (huan-le-song): the uploads' zh caption track is blank, so zh comes from our own ASR. faster-whisper
(asr_zh.py) hallucinated multilingual garbage on this show's BGM-heavy episodes and missed about half the dialogue;
SenseVoiceSmall (language="zh", ITN on) does not, at RTF ~0.04 on CPU. SenseVoice gives no sentence timestamps,
so timing comes from the VAD: fsmn-vad alone -> [[beg_ms, end_ms], ...], close segments merged (sv_text.merge_vad),
each segment recognised separately, its text converted to simplified Chinese (OpenCC t2s: SenseVoice sometimes
writes traditional characters) and split into cues at punctuation with time shared out by character count
(sv_text.split_segment, cues <= 8 s). Segments that are only tags / audio events (<|BGM|>, <|Laughter|> ...) are
dropped. Output: the same file asr_zh.py writes (one json3 event per cue, {tStartMs, dDurationMs, segs:[{utf8}]}),
atomically (tmp + rename), so proofread_zh.py and the ingest need no change and an interrupted run resumes at the
first episode without output. --wait polls for audio still downloading. Next step: proofread_zh.py.
Imports: stdlib, common.py / sv_text.py / asr_zh.py helpers (stdlib at import), and at run time funasr (+ numpy,
torch) and opencc. Models load from the local ModelScope cache when present (~/.cache/modelscope/models/
iic--SenseVoiceSmall, iic--speech_fsmn_vad_zh-cn-16k-common-pytorch; $MODELSCOPE_CACHE overrides), else from the
hub (ms). Long runs on the shared box: start with `setsid nohup`.
"""
import argparse, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg, episodes, select, save
from asr_zh import asr_path, audio_path, audio_ready, decode
from sv_text import merge_vad, speech_text, to_json3

MODEL = "iic/SenseVoiceSmall"
VAD = ("fsmn-vad", "iic/speech_fsmn_vad_zh-cn-16k-common-pytorch")
SR = 16000
SOURCE = "SenseVoiceSmall zh + fsmn-vad"


def local_model(repo, cache=None):
    """Snapshot dir of a ModelScope repo in the local cache (has config.yaml), else None. Loading from the
    directory avoids the hub round-trip funasr makes for a repo name even with disable_update=True."""
    cache = cache or os.environ.get("MODELSCOPE_CACHE") or os.path.join(os.path.expanduser("~"), ".cache", "modelscope")
    d = os.path.join(cache, "models", repo.replace("/", "--"), "snapshots", "master")
    return d if os.path.isfile(os.path.join(d, "config.yaml")) else None


def to_simplified(text, t2s):
    """SenseVoice text -> simplified Chinese; t2s is an OpenCC-like object with .convert() (no-op on simplified)."""
    return t2s.convert(text or "") if text else ""


class Models:
    def __init__(self, threads):
        import torch
        from funasr import AutoModel
        import opencc
        torch.set_num_threads(threads)
        def load(name, repo, **kw):
            common = dict(device="cpu", disable_update=True, hub="ms", **kw)
            path = local_model(repo)
            if path:
                try: return AutoModel(model=path, **common)
                except Exception as e: print(f"local {repo} failed ({type(e).__name__}); trying the hub", file=sys.stderr)
            return AutoModel(model=name, **common)
        self.vad = load(VAD[0], VAD[1], max_single_segment_time=15000)
        self.asr = load(MODEL, MODEL)
        self.t2s = opencc.OpenCC("t2s")

    def transcribe(self, wav, batch):
        """-> [(beg_ms, end_ms, simplified text)] for every VAD segment that carries words."""
        segs = merge_vad(self.vad.generate(input=wav)[0]["value"])
        out = []
        for k in range(0, len(segs), batch):
            part = segs[k:k + batch]
            chunks = [wav[b * SR // 1000:e * SR // 1000] for b, e in part]
            res = self.asr.generate(input=chunks, language="zh", use_itn=True, batch_size=len(chunks), disable_pbar=True)
            for (b, e), r in zip(part, res):
                text = to_simplified(speech_text(r.get("text", "")), self.t2s)
                if text: out.append((b, e, text))
        return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("show"); ap.add_argument("work"); ap.add_argument("--only")
    ap.add_argument("--threads", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    ap.add_argument("--batch", type=int, default=16, help="VAD segments per SenseVoice call")
    ap.add_argument("--wait", action="store_true", help="wait for audio still downloading instead of skipping")
    ap.add_argument("--poll", type=float, default=20.0)
    ap.add_argument("--force", action="store_true"); a = ap.parse_args()
    c = cfg(a.show)
    if c["source"] != "youtube-official" or c["target"] != "zh" or not c.get("zhAsr"):
        sys.exit("asr_sensevoice is for youtube-official zh shows with zhAsr")
    if a.batch < 1: ap.error("--batch must be >= 1")
    todo = []; skipped = 0
    for ep in select(episodes(a.show, a.work), a.only):
        if os.path.exists(asr_path(a.work, ep["youtubeId"])) and not a.force: skipped += 1; continue
        todo.append(ep)
    models = None; done = missing = 0
    for ep in todo:
        vid = ep["youtubeId"]; src = audio_path(a.work, vid)
        if not audio_ready(src):
            if not a.wait:
                missing += 1; print(f"{ep['code']}: no audio yet ({vid})", file=sys.stderr); continue
            while not audio_ready(src): time.sleep(a.poll)
            time.sleep(5)                                # let the downloader finish renaming/merging
        if models is None: models = Models(a.threads)
        t0 = time.time()
        out = to_json3(models.transcribe(decode(src), a.batch), SOURCE)
        save(asr_path(a.work, vid), out, compact=True)
        done += 1
        print(f"{ep['code']} {vid}: {len(out['events'])} cues {time.time() - t0:.0f}s", file=sys.stderr, flush=True)
    print(json.dumps({"written": done, "skipped": skipped, "missing": missing}))


if __name__ == "__main__": main()
