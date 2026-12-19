#!/usr/bin/env bash
set -euo pipefail
OUT=/workspace/tvshows-work/pr11-logs
cd /workspace/tvshows-work/wt-pr11
# Strip cloud credentials so the read-only review cannot call CF/GitHub APIs
env -u CLOUDFLARE_API_TOKEN -u CF_API_TOKEN -u GH_TOKEN -u GITHUB_TOKEN \
  WRANGLER_SEND_METRICS=false CLOUDFLARE_CF_FETCH_ENABLED=false \
  bash -lc 'claude -p "$(cat /workspace/tvshows-work/pr11-logs/brief-claude-review.md)" --model claude-opus-5-5 --effort high --allowedTools "Bash" "Read" "Glob" "Grep" --disallowedTools "Edit" "Write" "Bash(git push:*)" "Bash(git commit:*)" "Bash(git reset:*)" "Bash(git checkout:*)" "Bash(git clean:*)" "Bash(wrangler:*)" "Bash(npx wrangler:*)" "Bash(rm:*)" --add-dir /workspace/tvshows-work/wt-pr11 --add-dir /workspace/tvshows-work/pr11-logs --no-session-persistence' \
  > "$OUT/claude-review.md" 2> "$OUT/claude-review.err"
echo "exit=$?" >> "$OUT/claude-review.err"
