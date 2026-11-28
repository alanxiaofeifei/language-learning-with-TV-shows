"""Cantonese ASR (SenseVoiceSmall + fsmn-vad, FunASR) of the official audio -> subs/<id>.yue.asr.json3.

Usage (funasr venv, NOT the ytdlp one):
  OMP_NUM_THREADS=4 /home/box/venvs/funasr/bin/python pipeline/multi/asr_yue.py SHOW_ID WORKDIR
      [--only EP01,EP02|1-5] [--threads 4] [--batch 16] [--wait] [--force]
For yueAsr shows (kai-xin-su-di): the audio is spoken Cantonese, while the official zh-HK track is written standard
Chinese, so the yue lines come from our own ASR. Whisper hallucinates on this audio; SenseVoiceSmall with
language="yue" gives real Cantonese words (佢 咁 唔 啱 攞 俾 嘅) but no sentence timestamps, so timing comes from
the VAD: fsmn-vad alone -> [[beg_ms, end_ms], ...], close segments merged (yue_text.merge_vad), each segment
recognised separately, its text converted to Hong Kong traditional (OpenCC s2hk + yue_text.HK_FIXES) and split
into cues at sentence punctuation with time shared out by character count (yue_text.split_segment, cues <= 8 s).
Segments that are only tags / audio events (<|Laughter|>, <|BGM|>, <|Applause|> ...) are dropped.
Output: one json3 event per cue ({tStartMs, dDurationMs, segs:[{utf8}]}), written atomically (tmp + rename), so
an interrupted run resumes at the first episode without output. --wait polls for audio still downloading.
Next step: proofread_zh.py SHOW WORKDIR (yue profile).
Imports: stdlib, common.py / yue_text.py (stdlib only), and at run time funasr (+ its numpy/torch) and opencc.
Models load from the local ModelScope cache dir when present (~/.cache/modelscope/models/iic--SenseVoiceSmall,
iic--speech_fsmn_vad_zh-cn-16k-common-pytorch; $MODELSCOPE_CACHE overrides), else from the hub (ms). Long runs on the
shared box: start with `setsid nohup`.
"""
import argparse, json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg, episodes, select, save
from yue_text import merge_vad, speech_text, to_hk, to_json3

MODEL = "iic/SenseVoiceSmall"
VAD = ("fsmn-vad", "iic/speech_fsmn_vad_zh-cn-16k-common-pytorch")
SR = 16000

def local_model(repo, cache=None):
    """Snapshot dir of a ModelScope repo in the local cache (has config.yaml), else None. Loading from the
    directory avoids the hub round-trip funasr makes for a repo name even with disable_update=True."""
    cache = cache or os.environ.get("MODELSCOPE_CACHE") or os.path.join(os.path.expanduser("~"), ".cache", "modelscope")
    d = os.path.join(cache, "models", repo.replace("/", "--"), "snapshots", "master")
    return d if os.path.isfile(os.path.join(d, "config.yaml")) else None

def asr_path(work, vid): return os.path.join(work, "subs", f"{vid}.yue.asr.json3")
def audio_path(work, vid): return os.path.join(work, "audio", f"{vid}.m4a")

def audio_ready(path):
    return os.path.exists(path) and not os.path.exists(path + ".part")

def decode(src):
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", src, "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768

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
        self.s2hk = opencc.OpenCC("s2hk")

    def transcribe(self, wav, batch):
        """-> [(beg_ms, end_ms, HK text)] for every VAD segment that carries words."""
        segs = merge_vad(self.vad.generate(input=wav)[0]["value"])
        out = []
        for k in range(0, len(segs), batch):
            part = segs[k:k + batch]
            chunks = [wav[b * SR // 1000:e * SR // 1000] for b, e in part]
            res = self.asr.generate(input=chunks, language="yue", use_itn=True, batch_size=len(chunks), disable_pbar=True)
            for (b, e), r in zip(part, res):
                text = to_hk(speech_text(r.get("text", "")), self.s2hk)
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
    if c["source"] != "youtube-official" or c["target"] != "yue" or not c.get("yueAsr"):
        sys.exit("asr_yue is for youtube-official yue shows with yueAsr")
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
        out = to_json3(models.transcribe(decode(src), a.batch), "SenseVoiceSmall")
        save(asr_path(a.work, vid), out, compact=True)
        done += 1
        print(f"{ep['code']} {vid}: {len(out['events'])} cues {time.time() - t0:.0f}s", file=sys.stderr, flush=True)
    print(json.dumps({"written": done, "skipped": skipped, "missing": missing}))

if __name__ == "__main__": main()
