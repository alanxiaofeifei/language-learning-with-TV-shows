"""Whisper ASR (faster-whisper) of the official audio -> YouTube-json3-shaped subs/<id>.<lang>.asr.json3.

Usage: python pipeline/multi/asr_zh.py SHOW_ID WORKDIR [--only EP01,EP02|1-5] [--threads 8]
                                       [--model large-v3-turbo] [--wait] [--force] [--allow-whisper]
One script, two language profiles (PROFILES), picked from the show config:
  zh (zhAsr, huan-le-song): Mandarin, the upload's zh caption track is blank -> subs/<id>.zh-Hans.asr.json3.
  vi (viAsr, gao-nep-gao-te): Southern Vietnamese, only noisy YouTube auto captions exist -> subs/<id>.vi.asr.json3.
Shows configured with "asr": "sensevoice" use asr_sensevoice.py. Pass --allow-whisper to override.
Settings: int8 on CPU, beam 5, vad_filter, condition_on_previous_text False, an initial prompt in the target language.
The audio is decoded to 16 kHz mono PCM through ffmpeg + numpy (passing the m4a path to transcribe() fails on this
box). Reads audio/<id>.m4a, writes one event per Whisper segment ({tStartMs, dDurationMs, segs:[{utf8}]}),
atomically (tmp + rename), so an interrupted run resumes at the first episode without output. --wait polls for
audio that is still downloading (missing or with a .part file) instead of skipping it. Next step: proofread_zh.py.
Long runs on the shared box: start with `setsid nohup`.
"""
import argparse, json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import cfg, episodes, select, save

# Per target language: config flag, Whisper language, output suffix (subs/<id><suffix>), initial prompt.
# The vi prompt is our own made-up text: it seeds tone marks, punctuation and Southern spelling (má, nghen, vậy).
PROFILES = {
    "zh": {"flag": "zhAsr", "language": "zh", "suffix": ".zh-Hans.asr.json3", "prompt": "以下是普通话电视剧台词，使用简体中文。"},
    "vi": {"flag": "viAsr", "language": "vi", "suffix": ".vi.asr.json3",
           "prompt": "Lời thoại phim truyền hình miền Nam Việt Nam, viết tiếng Việt có dấu và dấu câu. Dạ, con biết rồi má. Vậy hả? Thôi, để mai tính nghen."},
}
PROMPT = PROFILES["zh"]["prompt"]

def profile(c):
    """The PROFILES entry for a youtube-official ASR show config, or None."""
    prof = PROFILES.get(c.get("target"))
    return prof if prof and c.get("source") == "youtube-official" and c.get(prof["flag"]) else None

def asr_path(work, vid, lang="zh"): return os.path.join(work, "subs", f"{vid}{PROFILES[lang]['suffix']}")
def audio_path(work, vid): return os.path.join(work, "audio", f"{vid}.m4a")

def audio_ready(path):
    return os.path.exists(path) and not os.path.exists(path + ".part")

def to_json3(segments, model_name, lang="zh"):
    """Whisper segments (objects with .start/.end seconds and .text) -> json3 dict; empty texts dropped."""
    events = []
    for s in segments:
        t = (s.text or "").strip()
        if not t: continue
        start = int(round(s.start * 1000)); end = max(start, int(round(s.end * 1000)))
        events.append({"tStartMs": start, "dDurationMs": end - start, "segs": [{"utf8": t}]})
    return {"events": events, "source": f"faster-whisper {model_name} {lang}"}

def decode(src):
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", src, "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768

def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("show"); ap.add_argument("work"); ap.add_argument("--only")
    ap.add_argument("--threads", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    ap.add_argument("--model", default="large-v3-turbo")
    ap.add_argument("--wait", action="store_true", help="wait for audio still downloading instead of skipping")
    ap.add_argument("--poll", type=float, default=20.0)
    ap.add_argument("--allow-whisper", action="store_true", help='run even if the show sets "asr": "sensevoice"')
    ap.add_argument("--force", action="store_true"); a = ap.parse_args()
    c = cfg(a.show); prof = profile(c)
    if not prof: sys.exit("asr_zh is for youtube-official shows with zhAsr (zh) or viAsr (vi)")
    lang = c["target"]
    if c.get("asr", "whisper") != "whisper" and not a.allow_whisper:
        sys.exit(f"{a.show} uses asr={c['asr']}: run asr_sensevoice.py (or pass --allow-whisper)")
    todo = []; skipped = 0
    for ep in select(episodes(a.show, a.work), a.only):
        if os.path.exists(asr_path(a.work, ep["youtubeId"], lang)) and not a.force: skipped += 1; continue
        todo.append(ep)
    model = None; done = missing = 0
    for ep in todo:
        vid = ep["youtubeId"]; src = audio_path(a.work, vid)
        if not audio_ready(src):
            if not a.wait:
                missing += 1; print(f"{ep['code']}: no audio yet ({vid})", file=sys.stderr); continue
            while not audio_ready(src): time.sleep(a.poll)
            time.sleep(5)                                # let the downloader finish renaming/merging
        if model is None:
            from faster_whisper import WhisperModel
            model = WhisperModel(a.model, device="cpu", compute_type="int8", cpu_threads=a.threads)
        t0 = time.time()
        segs, _ = model.transcribe(decode(src), language=prof["language"], beam_size=5, vad_filter=True,
                                   condition_on_previous_text=False, initial_prompt=prof["prompt"])
        out = to_json3(segs, a.model, lang)
        save(asr_path(a.work, vid, lang), out, compact=True)
        done += 1
        print(f"{ep['code']} {vid}: {len(out['events'])} segs {time.time() - t0:.0f}s", file=sys.stderr, flush=True)
    print(json.dumps({"written": done, "skipped": skipped, "missing": missing}))

if __name__ == "__main__": main()
