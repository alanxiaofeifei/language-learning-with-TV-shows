#!/bin/bash
# Wait until all clips are verified (or 3h), then build site/private and deploy the PREVIEW worker only.
cd /workspace/tvshows-work/venhadicon
for i in $(seq 1 180); do [ $(ls gen/*.clips.done 2>/dev/null | wc -l) -ge 82 ] && break; bash /workspace/tvshows-work/resume.sh >/dev/null 2>&1; sleep 60; done
python3 /workspace/language-learning-with-TV-shows/pipeline/build_site_data.py . && cd /workspace/language-learning-with-TV-shows && CLOUDFLARE_ACCOUNT_ID=ea884be522b147922e986feade4a2cfb npx wrangler deploy --env preview 2>&1 | tail -5
echo FINALIZED $(date)
