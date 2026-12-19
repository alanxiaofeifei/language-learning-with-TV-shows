#!/bin/bash
# Idempotent resume for the Về nhà đi con pipeline. Safe to run any time.
cd /workspace/tvshows-work/venhadicon
# 1) stale clip locks (no live cut_clips for that part)
for l in gen/*.lock; do [ -d "$l" ] || continue; t=$(basename $l .lock); pgrep -f "cut_clips.py gen/$t.phrases" >/dev/null || rmdir "$l"; done
# 2) bilingual lines/SRT (skips parts with .vi-zh.srt)
pgrep -f run_all.sh >/dev/null || [ $(ls gen/P*.vi-zh.srt | wc -l) -ge 82 ] || nohup /workspace/tvshows-work/run_all.sh >> gen/run.log 2>&1 &
# 3) audio downloads (skip existing)
pgrep -f dl_audio >/dev/null || nohup bash /workspace/tvshows-work/dl_audio.sh >> audio_dl.log 2>&1 &
# 4) phrases for parts that lack them (video id after -- because IDs may start with '-')
for n in $(seq 1 82); do t=$(printf P%02d $n); [ -s gen/$t.lines.json ] && [ ! -s gen/$t.phrases.json ] || continue
  vid=$(awk -F'\t' -v i=$((83-n)) '$1+0==i{print $2}' playlist_vfc.tsv)
  LLM_USAGE_LOG=$PWD/gen/usage.jsonl python3 /workspace/language-learning-with-TV-shows/pipeline/extract_phrases.py gen/$t.lines.json -- $vid $n gen/$t.phrases.json 2>>gen/$t.phr.log; done
# 5) clip workers (2 x 4 threads; more thrashes the 8-core box)
w=$(pgrep -f clip_worker.sh | wc -l); for m in fwd rev; do [ $w -ge 2 ] && break; nohup /workspace/tvshows-work/clip_worker.sh $m >> gen/clip_workers.log 2>&1 & w=$((w+1)); sleep 2; done
echo "srt $(ls gen/*.vi-zh.srt | wc -l) phrases $(ls gen/*.phrases.json | wc -l) clips.done $(ls gen/*.clips.done 2>/dev/null | wc -l) audio $(ls audio/*.m4a | wc -l)"
# 6) clip pass 2 (window mode) — clear stale lock2, keep 2 workers
if ! pgrep -f clip_worker2.sh >/dev/null && [ $(ls gen/*.clips2.done 2>/dev/null | wc -l) -lt 82 ]; then
  rmdir gen/*.lock2 2>/dev/null; for m in fwd rev; do nohup /workspace/tvshows-work/clip_worker2.sh $m >> gen/clip_workers2.log 2>&1 & sleep 2; done
fi
