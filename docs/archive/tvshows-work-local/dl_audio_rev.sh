cd /workspace/tvshows-work/venhadicon
cut -f2 playlist_vfc.tsv | tac | while read id; do test -s audio/$id.m4a && continue; yt-dlp -q --no-progress -f bestaudio -x --audio-format m4a -o "audio/%(id)s.%(ext)s" --sleep-requests 1 "https://youtu.be/$id" 2>&1 | grep -v -i impersonat; echo "$id $?"; done
