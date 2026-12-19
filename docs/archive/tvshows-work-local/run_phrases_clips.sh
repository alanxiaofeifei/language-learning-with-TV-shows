#!/bin/bash
# Loop until all 82 parts have phrases and clip verification. Safe to re-run.
cd /workspace/tvshows-work/venhadicon
export LLM_USAGE_LOG=/workspace/tvshows-work/venhadicon/gen/usage.jsonl
P=/workspace/language-learning-with-TV-shows/pipeline
PY=/home/box/venvs/ytdlp/bin/python
for round in $(seq 1 200); do
  pending=0
  # phrases (LLM), 6 parallel
  for n in $(seq 1 82); do t=$(printf P%02d $n); [ -s gen/$t.lines.json ] && [ ! -s gen/$t.phrases.json ] && echo $n; done | \
    xargs -P 6 -I{} sh -c 'n={}; t=$(printf P%02d $n); vid=$(python3 -c "import json;print([p[\"videoId\"] for p in json.load(open(\"/workspace/language-learning-with-TV-shows/data/ve-nha-di-con/parts.json\"))[\"parts\"] if p[\"part\"]==$n][0])"); python3 '$P'/extract_phrases.py gen/$t.lines.json $vid $n gen/$t.phrases.json 2>>gen/$t.phr.log'
  # clips (whisper), 2 parallel x 4 threads
  for n in $(seq 1 82); do t=$(printf P%02d $n); vid=$(awk -F'\t' -v i=$((83-n)) '$1+0==i{print $2}' playlist_vfc.tsv)
    [ -s gen/$t.phrases.json ] && [ ! -e gen/$t.clips.done ] && [ -s audio/$vid.m4a ] && echo "$t $vid"; done | \
    xargs -P 2 -L 1 sh -c ''$PY' '$P'/cut_clips.py gen/$0.phrases.json gen/$0.lines.json audio/$1.m4a gen/clips/$0 --threads 4 2>gen/$0.clip.log && touch gen/$0.clips.done; echo "$0 clips $?"'
  done_n=$(ls gen/*.clips.done 2>/dev/null | wc -l)
  echo "round $round: clips done $done_n"
  [ "$done_n" -ge 82 ] && break
  sleep 60
done
