#!/usr/bin/env bash
set -euo pipefail
OUT=/workspace/tvshows-work/pr11-logs
cd /workspace/tvshows-work/wt-pr11
env -u CLOUDFLARE_API_TOKEN -u CF_API_TOKEN -u GH_TOKEN -u GITHUB_TOKEN \
  WRANGLER_SEND_METRICS=false CLOUDFLARE_CF_FETCH_ENABLED=false \
  agy --model gemini-4-neon-high --dangerously-skip-permissions --add-dir /workspace/tvshows-work/wt-pr11 --add-dir /workspace/tvshows-work/pr11-logs --print "$(cat /workspace/tvshows-work/pr11-logs/brief-agy-test.md)" \
  > "$OUT/agy-test.log" 2> "$OUT/agy-test.err"
echo "exit=$?" >> "$OUT/agy-test.err"
