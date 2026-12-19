#!/bin/bash
# One clip worker; run several. Uses mkdir locks so workers never share a part.
cd /workspace/tvshows-work/venhadicon
export OMP_NUM_THREADS=4
P=/workspace/language-learning-with-TV-shows/pipeline; PY=/home/box/venvs/ytdlp/bin/python
order=$(seq 1 82); [ "$1" = rev ] && order=$(seq 82 -1 1)
for pass in $(seq 1 60); do
  left=0
  for n in $order; do
    t=$(printf P%02d $n); [ -e gen/$t.clips.done ] && continue; left=1
    vid=$(awk -F'\t' -v i=$((83-n)) '$1+0==i{print $2}' playlist_vfc.tsv)
    [ -s gen/$t.phrases.json ] && [ -s audio/$vid.m4a ] || continue
    [ -e gen/$t.clip.log ] && [ ! -d gen/$t.lock ] && [ $(( $(date +%s) - $(stat -c %Y gen/$t.clip.log) )) -lt 900 ] && continue
    mkdir gen/$t.lock 2>/dev/null || continue
    $PY $P/cut_clips.py gen/$t.phrases.json gen/$t.lines.json audio/$vid.m4a gen/clips/$t --threads 4 2>gen/$t.clip.log && touch gen/$t.clips.done
    echo "$t $?"; rmdir gen/$t.lock
  done
  [ $left = 0 ] && break; sleep 60
done
