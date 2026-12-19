#!/bin/bash
# Wait for clip pass-2 (do not kill/restart running cut_clips), then rebuild
# site/private and deploy PREVIEW only. Safe to re-run (idempotent wait + overwrite).
set -u
WORKDIR=/workspace/tvshows-work/venhadicon
REPO=/workspace/language-learning-with-TV-shows
LOG=/workspace/tvshows-work/finalize_preview.log
RESULT=/workspace/tvshows-work/finalize_preview.result.json
ACCOUNT=ea884be522b147922e986feade4a2cfb
exec >>"$LOG" 2>&1
echo "==== start $(date) pid $$ ===="

done_count() { ls "$WORKDIR"/gen/*.clips2.done 2>/dev/null | wc -l; }

# Wait up to 3 hours. If workers die early, resume.sh starts new ones only when none are running.
for i in $(seq 1 180); do
  n=$(done_count)
  running=$(pgrep -f 'cut_clips.py|clip_worker2.sh' | wc -l)
  echo "$(date '+%H:%M:%S') clips2.done=$n/82 cut/worker_procs=$running"
  if [ "$n" -ge 82 ]; then
    echo "pass-2 complete"
    break
  fi
  if [ "$running" -eq 0 ]; then
    echo "workers idle with $n/82; calling resume.sh (starts clip_worker2 only if none running)"
    bash /workspace/tvshows-work/resume.sh || true
  fi
  if [ "$i" -eq 180 ]; then
    echo "TIMEOUT after 3h with $n/82; deploying what we have"
  fi
  sleep 60
done

# Let any just-finished writer flush
sleep 5
n=$(done_count)
echo "building site data with clips2.done=$n"
cd "$WORKDIR"
python3 "$REPO/pipeline/build_site_data.py" "$WORKDIR"
echo "build exit $?"

cd "$REPO"
echo "npm test"
npm test
echo "test exit $?"

echo "deploying PREVIEW only"
CLOUDFLARE_ACCOUNT_ID="$ACCOUNT" npx wrangler deploy --env preview
echo "wrangler exit $?"

echo "verifying URLs"
pub_code=$(curl -sS -o /tmp/tv_preview_home.html -w '%{http_code}' https://tv-preview.alanzhu.dev/)
priv_headers=$(curl -sS -D - -o /tmp/tv_preview_priv.body -w '%{http_code}' https://tv-preview.alanzhu.dev/private/data/index.json)
priv_code=$(echo "$priv_headers" | tail -1)
priv_loc=$(curl -sSI https://tv-preview.alanzhu.dev/private/data/index.json | tr -d '\r' | awk 'tolower($1)=="location:"{print $2}')
echo "public=$pub_code private_final=$priv_code location=$priv_loc"

python3 - << PY
import json, os, glob
from datetime import datetime, timezone, timedelta
tz = timezone(timedelta(hours=7))
work = "/workspace/tvshows-work/venhadicon"
repo = "/workspace/language-learning-with-TV-shows"
stats = json.load(open(os.path.join(work, "gen", "build_stats.json")))
# usage
hit=miss=out=n=0
providers=set()
for line in open(os.path.join(work,"gen","usage.jsonl")):
    if not line.strip(): continue
    r=json.loads(line); n+=1
    providers.add(r.get("provider") or r.get("model"))
    hit += int(r.get("hit") or 0); miss += int(r.get("miss") or 0); out += int(r.get("out") or 0)
cost_off = miss*0.15e-6 + hit*0.003e-6 + out*0.60e-6
cost_peak = miss*0.30e-6 + hit*0.006e-6 + out*1.20e-6
# sample assets
srt = sorted(glob.glob(os.path.join(repo,"site/private/srt/*.srt")))
clips = []
for root, dirs, files in os.walk(os.path.join(repo,"site/private/audio")):
    for f in files:
        if f.endswith(".mp3"):
            clips.append(os.path.join(root,f))
outj = {
  "finishedAt": datetime.now(tz).isoformat(timespec="seconds"),
  "clips2Done": int(open("/dev/stdin").read()) if False else None,
}
PY
# simpler result write in shell+python
python3 - "$n" "$pub_code" "$priv_loc" << 'PY'
import json,os,sys,glob
from datetime import datetime,timezone,timedelta
n, pub, loc = sys.argv[1], sys.argv[2], sys.argv[3]
work="/workspace/tvshows-work/venhadicon"
repo="/workspace/language-learning-with-TV-shows"
stats=json.load(open(f"{work}/gen/build_stats.json"))
hit=miss=out=calls=0; prov=set(); models=set()
for line in open(f"{work}/gen/usage.jsonl"):
    if not line.strip(): continue
    r=json.loads(line); calls+=1
    if r.get("provider"): prov.add(r["provider"])
    if r.get("model"): models.add(r["model"])
    hit+=int(r.get("hit") or 0); miss+=int(r.get("miss") or 0); out+=int(r.get("out") or 0)
srts=sorted(glob.glob(f"{repo}/site/private/srt/*.srt"))
clips=[]
for root,_,files in os.walk(f"{repo}/site/private/audio"):
    clips += [os.path.join(root,f) for f in files if f.endswith(".mp3")]
sample_srt = os.path.relpath(srts[0], repo+"/site") if srts else None
sample_clip = os.path.relpath(clips[0], repo+"/site") if clips else None
res={
  "finishedAt_UTC7": datetime.now(timezone(timedelta(hours=7))).isoformat(timespec="seconds"),
  "clips2Done": int(n),
  "stats": stats,
  "usage": {
    "calls": calls,
    "providers": sorted(prov) or ["deepseek-chat (legacy log)"],
    "models": sorted(models),
    "prompt_cache_hit_tokens": hit,
    "prompt_cache_miss_tokens": miss,
    "completion_tokens": out,
    "est_usd_flash_offpeak": round(miss*0.15e-6 + hit*0.003e-6 + out*0.60e-6, 4),
    "est_usd_flash_peak": round(miss*0.30e-6 + hit*0.006e-6 + out*1.20e-6, 4),
    "pricing_note": "Official DeepSeek V4.1 Flash 2026 rates; deepseek-chat is a legacy alias billed at Flash. usage.jsonl has no timestamps; generation around 17:00 UTC Fri 2026-11-27 is off-peak."
  },
  "sampleSrt": sample_srt,
  "sampleClip": sample_clip,
  "privateSrtCount": len(srts),
  "privateClipCount": len(clips),
  "preview": {
    "url": "https://tv-preview.alanzhu.dev/",
    "publicHttp": pub,
    "privateAnonymousLocation": loc,
  }
}
json.dump(res, open("/workspace/tvshows-work/finalize_preview.result.json","w"), indent=2, ensure_ascii=False)
print(json.dumps(res, indent=2, ensure_ascii=False))
PY

echo "==== end $(date) ===="
