#!/bin/bash
# Second clip pass (window mode) for phrases without a verified clip. Idempotent: per-phrase checkpoint + gen/Pxx.clips2.done.
cd /workspace/tvshows-work/venhadicon
export OMP_NUM_THREADS=4
P=/workspace/language-learning-with-TV-shows/pipeline; PY=/home/box/venvs/ytdlp/bin/python
order=$(seq 1 82); [ "$1" = rev ] && order=$(seq 82 -1 1)
for n in $order; do
  t=$(printf P%02d $n); [ -e gen/$t.clips2.done ] && continue
  mkdir gen/$t.lock2 2>/dev/null || continue
  vid=$(awk -F'\t' -v i=$((83-n)) '$1+0==i{print $2}' playlist_vfc.tsv)
  $PY $P/cut_clips.py gen/$t.phrases.json gen/$t.lines.json audio/$vid.m4a gen/clips/$t --mode window --min-score 0.75 --threads 4 2>gen/$t.clip2.log && touch gen/$t.clips2.done
  echo "$t $?"; rmdir gen/$t.lock2
done
