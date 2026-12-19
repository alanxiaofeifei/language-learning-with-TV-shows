#!/bin/bash
# run bilingual pipeline for all parts with captions, 6 parallel
cd /workspace/tvshows-work/venhadicon
export LLM_USAGE_LOG=/workspace/tvshows-work/venhadicon/gen/usage.jsonl
python3 - <<'P' > /tmp/jobs.txt
import json,glob
d=json.load(open('/workspace/language-learning-with-TV-shows/data/ve-nha-di-con/parts.json'))
for p in d['parts']:
    idx=83-p['part']; f=glob.glob(f"subs/{idx:02d}_{p['videoId']}.vi-orig.json3")
    if f: print(f"{f[0]} gen/P{p['part']:02d}")
P
cat /tmp/jobs.txt | xargs -P 6 -L 1 sh -c 'test -s "$1.vi-zh.srt" || python3 /workspace/language-learning-with-TV-shows/pipeline/captions_to_bilingual.py "$0" "$1" 2>"$1.log"; echo "$1 $?"'
