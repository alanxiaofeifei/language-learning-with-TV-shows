# tvshows-work (Về nhà đi con) — 2026-11-27
- Repo: /workspace/language-learning-with-TV-shows, branch plan/ve-nha-di-con, draft PR #1.
- venhadicon/playlist_vfc.tsv: VFC playlist (index 01 = final part; story part = 83 - index).
- venhadicon/subs/: info.json + vi-orig/vi json3 auto captions for 81/82 (P06 I4SNxJyWW-4 has none).
- venhadicon/audio/08B-aPzkLAg.m4a: P01 audio (private, do not commit). clips/: test cuts.
- venhadicon/sample/VeNhaDiCon_P01_08B-aPzkLAg.srt: bilingual VI+ZH sample (396 cues). phrases: vfc-p01.phrases.json.
- yt-dlp: /home/box/venvs/ytdlp/bin/yt-dlp (also has faster-whisper; pass numpy audio, av.open bug).
## Phase 2+3 (2026-11-28)
- Resume everything: `bash /workspace/tvshows-work/resume.sh` (idempotent: done markers gen/Pxx.clips.done, locks gen/Pxx.lock, skips existing SRT/phrases/audio).
- Build + preview deploy: `python3 pipeline/build_site_data.py /workspace/tvshows-work/venhadicon` then `npx wrangler deploy --env preview` in the repo.
- LLM: pipeline/llm.py DeepSeek primary, GLM glm-4.6 fallback; usage in gen/usage.jsonl; per-part provider in gen/Pxx.meta.json.

## GRO-14 executor (2026-11-28 ~02:35 Asia/Saigon, UTC+7)
- Clip pass-2 still running (clip_worker2.sh fwd+rev, plus one extra fwd). Do not restart or kill. Progress: 22/82 clips2.done at 02:34; currently P12/P13/P71.
- All 82 SRT + phrases + pass-1 clips already exist. Local site/private built at 02:04 (82 parts, 28900 lines, 1239 phrases, 292 verified clips). GLM fallback: none.
- LLM: 1368 DeepSeek calls (deepseek-chat; 0 GLM). Tokens: cache-hit 343,168, cache-miss 2,936,834, output 1,351,639. usage.jsonl has no timestamps; file mtime 00:49 UTC+7 = 17:49 UTC Friday = off-peak. At official 2026 V4.1 Flash rates (legacy `deepseek-chat` alias): ~US$1.25 off-peak (miss $0.15, hit $0.003, out $0.60 / 1M). Peak would be ~2x. No R2: Worker static assets under site/private/.
- Access already in place, not modified: apps "TV study private" (tv.alanzhu.dev/private, AUD 7ced6fd4…) and "TV study private (preview)" (tv-preview.alanzhu.dev/private, AUD ea7514ed…), reusable policy "Quota dashboard owner via Google" = owner Gmail + Google login only. wrangler.jsonc AUDs match. Free Website plan.
- Preview worker language-learning-with-tv-shows-preview last deployed 2026-11-27 19:04 UTC (02:04 UTC+7) with new site; anonymous /private/* → 302 Access login (verified). Production tv.alanzhu.dev still the pre-rebuild site (last deploy 18:41 UTC+7 on 27 Nov) — will not touch.
- Next: wait for clips2.done=82 (finalize_preview.sh, 3h cap), rebuild site/private, npm test, wrangler deploy --env preview only, verify public 200 + /private 302, update docs/STATUS.md + PR #1, push branch. No production deploy, no Access changes, no copyrighted files in Git.

## GRO-14 executor (2026-11-28 03:40 Asia/Saigon, UTC+7)
- Did not start or kill clip workers / finalize. Parent-restarted finalize_preview.sh finished pass-2 (82/82) and rebuilt site/private: 82 parts, 28900 lines, 1239 phrases, 419 clips, glmParts []. npm test 10/10.
- wrangler deploy --env preview failed inside finalize: no CLOUDFLARE_API_TOKEN in the detached env. This executor shell also has no token (only CLOUDFLARE_ACCOUNT_ID). node_modules had been wiped; restored with npm ci (wrangler 4.167.0). Did not hunt token files. Did not deploy production. Did not change Access.
- Live preview is still the 02:04 UTC+7 (292-clip) Worker. Anonymous browser-UA checks: / 200, /private data/SRT/clip 302 to Access. Sample local assets: site/private/srt/VeNhaDiCon_P01_08B-aPzkLAg.srt, site/private/audio/P01/p01-12.mp3. Parts with 0 clips: P04, P07, P46.
- Docs: AGENTS.md + STATUS.md committed and pushed (76958fa, then STATUS follow-up). Draft PR #1 title/body updated, still draft, not merged.
- Blocking: preview redeploy of the 419-clip tree needs CLOUDFLARE_API_TOKEN in the environment, then `npx wrangler deploy --env preview` from the repo with CLOUDFLARE_ACCOUNT_ID=ea884be522b147922e986feade4a2cfb.

## GRO-14 executor (2026-11-28 05:59 Asia/Saigon, UTC+7)
- Token was present in the environment (confirmed set, not printed). Did not rebuild: local `site/private` already matched the 03:38 finalize (82 SRT, 82 parts, 28,900 lines, 1,239 phrases, 419 unique clips). `npm test` 10/10.
- Preview-only deploy succeeded: `CLOUDFLARE_ACCOUNT_ID=ea884be522b147922e986feade4a2cfb npx wrangler deploy --env preview`. Worker `language-learning-with-tv-shows-preview`, route `tv-preview.alanzhu.dev`. Current Version ID `5421497f-9f05-42b8-bef9-e55a8bbd4976` (created 2026-11-27T22:59:05Z = 05:59 UTC+7). Wrangler read 742 site files and uploaded 128 new/modified assets (including `/private/data/index.json` and the new pass-2 clips; 520 already present). That 128 delta matches 127 new clips (419 − 292) plus the rebuilt index. Production was not deployed; Access apps were not changed; no Cloudflare resources were deleted.
- Anonymous verification (browser User-Agent, 05:59 UTC+7): `https://tv-preview.alanzhu.dev/` → 200 (title 看剧学越南语 · 回家吧，孩子); `/private`, `/private/`, and `/private/data/index.json` → 302 to `alaninsights.cloudflareaccess.com` preview Access login (AUD kid ea7514ed…). Owner login / authenticated asset fetch still not done from this box.
- Next: Alan reviews the preview; production deploy and merge of draft PR #1 wait for his go-ahead.

## t186u executor (2026-11-28 06:28 Asia/Saigon, UTC+7)
- Language picker home; VI ready with short (12w) + long (260w / 5y) tracks; five other languages are placeholders. Motion + aesthetic upgrade. agy plan-mode review (gemini-4-argon-high) found 2 blockers + 5 majors; all of those plus several minors were fixed before deploy. DeepSeek/GLM spend this pass: $0.
- Preview-only deploy: version `0cea8dfa-e242-4d18-ac38-460b82d69bae`. Anon `/` 200, `/private` 302. Production not yet deployed at this note.

## t186u production (2026-11-28 06:30 Asia/Saigon, UTC+7)
- Feature commit `d77b384666b57cdb0b64b0cc792a150e93c03077` pushed; PR #1 marked ready and merged (`00fce0dc354c33fcb80aeae8ca5182ca03ad0323`).
- Production deploy (default env only): Worker `language-learning-with-tv-shows`, version `5be4defe-3578-4833-92dd-a264a4b650cb`. 629 assets uploaded including private 419 clips. Anon `https://tv.alanzhu.dev/` 200; `/private` 302 to production Access AUD 7ced6fd4…. Access policies unchanged.

## Multi-language phase 1 (2026-11-28 07:30+ UTC+7)
- Access: new reusable policy "TV study: Alan + Linh via Google" (Alan + Linh emails, require Google login IdP 99bcde41…, 8h) attached to BOTH apps "TV study private" and "TV study private (preview)" (AUDs unchanged 7ced6fd4… / ea7514ed…). Old shared policy "Quota dashboard owner via Google" untouched, now used by quota dashboard + project overview only (app_count 2). Anon /private still 302 on both hosts.
- Sources inventory: research/sources-2026-11-28.md. Starred repos list: research/starred.tsv.
- Work dirs: multi/dtt (都挺好: playlist.tsv, subs/<id>.{zh-Hans,en,vi}.json3, audio/<id>.m4a, fetch.sh/log), multi/friends (srt/SxxEyy.en.srt S01-S02, episodes.json, fetch.py), multi/probe.
- Claude Code implementing on branch feat/multilang-pilot: brief multi/briefs/claude-pilot.md, output claude-pilot.out.json.
- 欢乐颂1 official YouTube is geo-blocked in Vietnam.
- 08:18 Claude fix pass done (36/36 tests), branch feat/multilang-pilot pushed; run_full.sh still running (setsid), log multi/run_full.log.
- 09:09 UTC+7 status: run_full.sh (setsid) at 都挺好 extract_phrases EP38/46 (then cut_clips, build, then Friends steps which skip-existing). run_friends.sh (setsid, parallel: ingest/translate/extract Friends) at translate S01E09/48. watchdog.sh restarts run_full only if its log stalls >15 min (DeepSeek TimeoutErrors seen; 240 s timeout + retry self-recovers). Do not restart these jobs. LLM usage log multi/usage-full.jsonl (163 calls so far). USER_PREFS JSON prepared at /tmp/user_prefs.json (600, not in Git): set via `npx wrangler secret put USER_PREFS [--env preview] < /tmp/user_prefs.json` at deploy time.
- Remaining after data: confirm FULL_DONE + FRIENDS_DONE, rerun `build_show_data.py friends` if run_full built Friends before run_friends finished, npm test, agy final review of 3 fix commits, merge to main, preview deploy (+secret) + verify (/ 200, /private 302, /private/me.json 302 anon), production deploy + verify.
- 10:56 race fixed: run_friends stopped 10:52 (only run_full translator remains; watchdog restarted it 10:55 after 15-min DeepSeek stall). Started run_friends_phr.sh (phrases for S01E01-15 only, setsid) and Codex ingest worktree /workspace/tvshows-work/wt-ingest branch feat/more-shows-ingest (log multi/briefs/codex-ingest.log).
- 11:42 FULL_DONE; friends built (48 eps, 691 phrases), dtt built; npm test 36/36. agy review2 log briefs/agy-review2.log (first run aborted). Next: review, merge, deploy.
- 11:53 agy review2: 0 blocker 0 major 3 minor; Codex fixed (8427c49), merged Codex ingest branch; tests run; next: PR/merge main, deploy
- 11:54 PR#2 merged to main 8a62627. next: preview deploy + USER_PREFS secret
- 11:56 preview deployed b8893249 verified anon
- 11:57 PROD deployed c62cf161 verified anon; STATUS updated
- 12:07 phase2: started run_en2.sh for seinfeld/silicon-valley/desperate-housewives (setsid, logs multi/run_en2_*.log, usage-phase2.jsonl). Codex branch feat/en-more-shows 761607b (catalog+episodes filter). jimaku Netflix ja srt S01E01-11 in multi/nigeru/srt.
- 12:09 pipeline jobs now run from snapshot worktree /workspace/tvshows-work/wt-run (detached HEAD of feat/en-more-shows, site/private symlinked) so Codex edits in main tree don't affect them; episodes_public writes site/shows/<id>/episodes.json inside wt-run — copy to main tree. Codex ja/fr on branch feat/ja-fr-shows. Lupin fr srt S01E01-05 + nigeru ja srt in multi/.
- 12:17 agy review3 (en shows): 0 blocker; Codex fixed 71862ec on feat/en-more-shows; feat/ja-fr-shows (Codex 07fa950) merged with it. TODO: after data jobs: copy episodes.json to site/shows, commit, ja/fr data jobs, review ja-fr, merge+deploy.
- 12:28 t191u: Alan zh-only translations; vi only for Linh & only zh/en shows. Stopped nigeru job (will restart zh-only after Codex branch change codex-zhonly on feat/ja-fr-shows). Lupin already had vi (sunk). USER_PREFS needs hideLangs: Alan [vi], Linh [].
- 12:30 t192u: no paid APIs. Stopped DeepSeek EN jobs (seinfeld at phrases S02E08, DH translate S01E14/22). Claude Code writing CLI backend in pipeline/llm.py (claude haiku + codex gpt-6-luna rotation; DeepSeek only LLM_ALLOW_PAID=1). After: review, restart run_en2.sh/run_jafr.sh on fresh snapshots.
- 13:01 seinfeld/SV/lupin/nigeru data done; DH phrases in progress; agy review5 started (briefs/agy-review5.log)
- 19:10 copied public episodes.json for seinfeld/silicon-valley/desperate-housewives into site/shows/; USER_PREFS updated with hideLangs (Alan [vi], Linh []). Next: tests + docs.
- 19:11 tests 47/47, check-no-private ok (124 files). Docs + public episodes.json committed. Next: PR merge, USER_PREFS, deploy.
- 19:11 PR#3 merged to main 06be58d. Next: USER_PREFS + preview deploy.
- 19:13 preview deployed 93b705fe, anon verified. Next: production secret + deploy.
- 19:15 PROD deployed 2a325dfc verified anon; STATUS commit pushed.

## Spanish shows (2026-11-28 ~21:30 UTC+7)
- SubDL key via `op read "op://j6bcqt33p64hbfy3m5ilfbhbpa/SubDL API/credential"` (env SUBDL_API_KEY for pipeline/multi/fetch_subdl.py). Auth only as query param. Probe: Cuervos only S04 has Spanish (12 eps; S01-S03 only other languages, "italian" ones really Italian). Flores S01 13, S02 9 (pack has 9), S03 none. Work dirs multi/club-de-cuervos, multi/la-casa-de-las-flores (srt/, gen/, subdl-manifest.json). NOTE: an early probe printed the API's returned download URL which embeds the key once into the agent tool output (not in any file/Git); consider rotating the SubDL key.
- Dev Claude Code opus-5.5 high (3 passes, branch feat/es-shows); review Codex gpt-6.2-astra xhigh then high (2 reviews); translation usage-es.jsonl: codex gpt-6-luna low 181 calls, claude haiku 165 calls. Run script multi/run_es.sh (worktree wt-run-es).
- Data: Cuervos 12 eps/12,221 lines/180 phrases; Flores 22 eps/10,925 lines/332 phrases (zh only).
- PR #4 merged 09dabfd; preview ed3a51df-7e13-40a6-8e5d-ea6cf01a454c; prod be3a7da1-f357-49e3-a6d0-9be5c65fbeb9; anon verified (/ 200, episodes.json 200, /private/* 302).
- Known gaps: Spanish lyric lines (trailing ♪, # wrapped) not stripped; Codex review 2's 6 findings fixed in bfe55e3 but not re-reviewed a third time.

## t206u item 1 + t207u tutorial (2026-11-28 ~23:30 UTC+7)
- Item 1 Spanish lyric cleanup: PR #5 merged 0ce4cb47; preview 06287157-e0bf-4ba1-acfc-4cd7b11c25a1, prod cdeff95e-55d9-45e3-897c-fc9d8da505f3. Cuervos 12,180 lines/180 cards; Flores 10,875/331 (1 card dropped). Old gen backup: multi/<show>/gen-old-lyrics. Codex reviews 3 & 4 left fetch_subdl.py hardening gaps (documented in docs/STATUS.md, not fixed). Review log multi/briefs/codex-es-review{3,4}.log.
- Tutorial: PR #6 merged be7e54bf; preview dac4b97d-d436-4f16-8f0b-1bea7a6e4517, prod f3c119a2-2675-4aaa-a3e2-d781942461dc. Page site/download.html (#/download); GD3 steps from gd.xychr.com docs; SnapAny uses youtube-video-saver page (per Alan t208u). Worktree wt-tut.
- NOT started: items 2 (DH S01E16), 3 (欢乐颂1), 4 (開心速遞), 5 (Gạo nếp gạo tẻ add-on).

## Item 2 + multi-show tutorial links (2026-11-28 ~23:55 UTC+7)
- PR #7 merged 8de37cca; preview d96afbeb-20e9-4986-a956-cf59517f8023; prod fef732bd-3ca5-4968-961a-0144f60fae43. DH S01E16 from SubDL EN pack (unpack file URL; the pack zip members mismatch, use unpack_files url), promo cue dropped; 587 lines zh+vi, 15 cards; 23 eps / 336 cards. Run script multi/run_dh16.sh, usage multi/usage-dh16.jsonl.
- Decisions (Alan): SubDL fetcher stays one-shot (no more hardening); key rotation declined — don't raise again.
- Item 3 candidate (not built): 大劇獨播MZTV (UCNORTw_uosRNGgdEjwdHvuw, 2.09M subs, claims 正版授權, operated by 南京美臻文化传播), playlist PLkvG4EWPDB0lfkMGmz15BSt3I6O_8Dmki (欢乐颂1 未刪減版, 42 eps), playable from VN box, ep1 has zh/en/ja/ko/es-419 subtitle tracks. Licensed distributor, not 正午阳光's own channel.

## Items 3-5 progress (updated 23:50 UTC+7, 28 Nov)
- Parent approved MZTV licensed playlist for 欢乐颂1 (caveat: licensed distributor 大劇獨播MZTV, not 正午阳光's channel). Then items 4, 5.
- Item 3: dir multi/ode (playlist.tsv 42, audio 42, en official subs only 27/42 — the rest truly have no English track), ASR = multi/ode/asr.py (2 workers: `asr.py ode 1 21 4`, `22 42 4`; resumable; waits only on audio). Build loop: multi/run_ode.sh (LLM_PROVIDERS=codex to save Claude quota; log run_ode.log; usage-ode.jsonl) runs in snapshot worktree wt-run-ode (detached at feat/ode-to-joy a408c22, site/private symlink). DO NOT restart; ends with RUN_ODE_DONE after build_show_data + episodes_public. Dev branch feat/ode-to-joy in wt-ode (Claude Code done: asr_zh.py, proofread_zh.py, tests 57/57).
- Claude subscription hit 5h limit at ~23:35, resets 00:50 UTC+7. Claude dev for item 4 (multi/briefs/claude-hks.md, worktree wt-hks branch feat/hk-sitcom stacked on feat/ode-to-joy) failed on the limit: RE-LAUNCH after 00:50 (same command: claude -p --model opus --effort high ... in wt-hks).
- Item 4 (kai-xin-su-di, 愛·回家之開心速遞 first 40 eps of playlist PLQfkll4IskLODYWs51o0W8tJqx6PR3581): multi/hks (playlist.tsv, audio 40, zh-HK official written subs). Whisper unusable on Cantonese; SenseVoiceSmall (venv /home/box/venvs/funasr, language=yue, fsmn-vad) works great; ToJyutping + opencc in ytdlp venv. Official zh-HK = zh translation line.
- Item 5 (gao-nep-gao-te): multi/gnt (playlist.tsv 30 regular eps; 2 specials excluded; audio 30; vi-orig auto captions as proofread context). Plan: Whisper vi ASR -> proofread -> zh (+en?) translation.
- 00:45 llm.py: invalid-escape JSON repair committed on feat/ode-to-joy (wt-run-ode updated); translate step restarted via run_ode loop
- 00:52 relaunched Claude dev item 4 in wt-hks (brief claude-hks.md; out claude-hks.out.json)
- 01:25 replaced run_ode.sh by 3 shards: multi/run_ode_shard.sh 1-14 | 15-28 | 29-42 (logs shard_*.log; providers claude,codex). After all print SHARD_DONE: run final build_show_data + episodes_public from wt-run-ode (python ytdlp venv).
- 01:33 Claude item-4 dev died on interruption (partial uncommitted work in wt-hks); relaunched with continuation brief claude-hks2.md
- 02:05 item 4 dev done by Claude (wt-hks feat/hk-sitcom 4d41088, 4 commits). Data build running: asr_yue.py (funasr venv, log hks/asr_yue.log) + 2 shards multi/run_hks_shard.sh 1-20|21-40 (hshard_*.log, usage-hks.jsonl) in wt-run-hks (detached 4d41088). Then build_show_data kai-xin-su-di. Item 3 shards still running (ode).
- 02:10 launched Claude dev item 5 (wt-gnt feat/gao-nep-gao-te stacked on feat/hk-sitcom; brief claude-gnt.md). If it dies, relaunch with CONTINUATION note (commit early).
- 02:25 hks shard 21-40 exited early (20-pass cap) -> relaunched as run_hks_shard2.sh (no cap). NOTE ode shards & hks 1-20 still have 20-pass cap: check SHARD_DONE really means all lines+phrases exist; relaunch with run_*_shard2 if not.
- 02:45 item 5 dev done by Claude (wt-gnt feat/gao-nep-gao-te 9a82f69, 4 commits on feat/hk-sitcom). gnt ASR chained to start when ode asr worker A (pid 349413) exits (asr_zh.py gao-nep-gao-te, 4 threads, log gnt/asr.log) in wt-run-gnt (detached). Then run multi/run_gnt_shard.sh ranges 1-10|11-20|21-30 (spot-check EP01 first).
- 03:12 FOUND ODE ASR quality problem: Whisper turbo (default temp fallback) produced multilingual garbage / huge gaps on several eps (e.g. 7u418jqFh4c EP38 154 cues kept 49; qOxQPcW0YyE EP04 362->120; l6uotQ7IJos, V_6nN4aPxvI, W6Y1Zd35m1w, isBZatIR3_4, nUaKE9bhw1g, jSP-s_xqUO0 also low). Audio itself fine (-21 dB). Plan: test temperature=0.0 / vad params on /tmp/ep38.pcm (script /tmp/zt.py), then re-ASR bad eps (delete asr + proofread + gen + phrases for them), same fix must go into asr_zh.py (commit on feat/ode-to-joy; propagates to hk/gnt branches via rebase) — gnt/yue ASR also check for same problem.
- Codex review of item 3 (gpt-6.2-astra): 2 P1: (1) proofread partial file suffix not gitignored (add *.partial.json to .gitignore + check-no-private); (2) apply() accepts reply without "t" as zero-edit success -> must require "t" list else retry/abort. TODO fix on feat/ode-to-joy.
- 03:35 DECISION: Whisper unusable on ODE (BGM-heavy eps: garbage/50% cues vs EN). Killed ode whisper workers+shards, moved old outputs to ode/old-whisper/. New plan: SenseVoiceSmall zh (tested on EP38 bad segment: perfect, RTF~0.04) for all 42 eps via new pipeline/multi/asr_sensevoice.py (Claude dev on feat/ode-to-joy, also P1 fixes), then run_ode_shard2.sh again. gnt (vi) Whisper must be spot-checked for the same BGM issue (SenseVoice has no vi). hks uses SenseVoice already.
- 03:40 launched Claude dev (opus medium) on feat/ode-to-joy: asr_sensevoice.py + sv_text + P1 fixes (brief claude-ode2.md)
- 03:45 Claude ode2 done (feat/ode-to-joy be96e94: SenseVoice asr_sensevoice.py + P1 fixes). wt-run-ode updated; SenseVoice ASR for ode running (ode/asr_sv.log). Next: shards via run_ode_shard2.sh 1-14|15-28|29-42 (note: set LLM providers default claude,codex).
- 03:56 SIGSTOPped gnt whisper asr (pkill -CONT -f 'asr_zh.py gao-nep-gao-te' to resume) to give CPU to ode SenseVoice
- 04:25 CLAUDE CLI AUTH EXPIRED ('OAuth session expired and could not be refreshed') -> haiku/opus unusable; needs user re-login (report to parent). All dev for items 3-5 already done; data builds fall back to codex (works). Reviews use codex gpt-6.2-astra (different tool than Claude dev: ok). Shell: shards print 'FAILED rc=0' wrongly (rc lost) - harmless, loops retry.
- 05:02 ode SV ASR 42/42 done; gnt whisper resumed (SIGCONT)
- 05:20 codex review round2 (2 P1 nits) fixed & committed on feat/ode-to-joy (HEAD a955776); wt-run-ode updated
- 05:40 ALL background jobs had died ~05:19 (env restart / tool timeout). Relaunched: gnt asr (asr2.log), ode shards (shard4_*.log), hks shards (hshard4_*.log). Avoid tool calls > 13 min.
- 06:55 item3 PR#8 merged; next preview+prod deploy from main clone (private data in site/private)
- 07:00 ITEM 3 SHIPPED: PR#8 merge c117cfc; preview ca584ccb-a82c-4252-a1ac-4ee1caa0cfb2; prod 17beb874-b7c9-4dfe-9d66-bc425e763cb4; anon checks OK (/ 200, episodes.json 200, /private/* 302 Access). Data: 42 eps, 26906 lines, 620 phrases/clips. Next: item 4 (hks) data finish -> rebase feat/hk-sitcom onto main, review, ship; item 5 gnt.
- 06:55 hk branch merged with main (codex resolved conflicts; commit 30db663). Next: wait hks phrases, codex review, build, ship item 4
- 07:20 ITEM 4 SHIPPED: PR#9 merge f1b26c0; preview 339ac083-c8d4-49c2-9533-ee36bc8cbb50; prod see below; 40 eps 14017 lines 612 phrases. Next item 5: gnt ASR (asr2.log) then run_gnt_shard.sh ranges.
- 07:25 gnt: Whisper vi ASR spot-check OK (no minute with ASR text << auto captions; sparse cue minutes are slow speech). gnt shards launched run_gnt_shard.sh 1-10|11-20|21-30 (gshard_*.log, codex only). Merging origin/main into feat/gao-nep-gao-te next (wt-gnt).
- 07:35 gnt branch merged with main (commit 769e14f); codex review running (briefs/codex-gnt-review.log)
- 07:38 item4 prod version 5623f781-4e8d-4888-9495-22a82b243e3a; reporting to parent; item 5 data in progress (resume: check gshard_*.log; when SHARD_DONE x3 + asr 30: write final_gnt.sh like final_hks.sh using wt-run-gnt (checkout feat/gao-nep-gao-te), run build_show_data, then codex review result, push PR, merge, deploy preview+prod, verify)
- 07:10 codex review item5: NO P0/P1. EP26 ASR ok via asr_robust A.
- 07:55 ITEM 5 SHIPPED: PR#10 merge fdeb82a; preview f2e70508-7b57-4a8f-b1b0-f5baf1df5d1a; prod d74768b1-a232-4d30-80a1-d223aa2edb03; anon checks OK. 30 eps, 16946 lines, 460 phrases/clips. ALL 5 ITEMS DONE (1 es lyrics, 2 DH16, 3 欢乐颂, 4 開心速遞, 5 Gạo nếp). Leftover: stopped bg jobs none; worktrees wt-* remain.
