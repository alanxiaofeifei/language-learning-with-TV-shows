# STATUS

Updated 2026-12-25.

## 进度备份、多国受邀人体验与后续剧集规划 (2026-12-25) — 代码完成，待 PR 合并与部署

- **GitHub 追踪**：Issues #16–#21（总览见 [`docs/ROADMAP-NEXT-SHOWS.md`](ROADMAP-NEXT-SHOWS.md)）。
- **学习进度告知与导入/导出（#16）**：新增纯模块 `site/lib/progress.js`（白名单 key、防原型污染、<= 5 MB 校验、字段清洗、`merge` / `replace` 两种导入模式）及 `tests/progress.test.js`。首页、短期/长期轨道页、复习页、菜单和页脚均提供本地存储告知与原生 `<dialog>` 导入/导出弹窗。
- **多国/多母语受邀人体验（#17）**：界面扩展为 `zh` / `zh-Hant` / `en` / `vi` 四语，讲解支持 `zh` / `en` / `vi`；新增菜单「显示越南语翻译」自助开关（解除默认 `hideLangs: ["vi"]`）、邀请链接参数（`?ui=&explain=&langs=&showVi=`）、浏览器语言自动检测（不覆盖已有 `USER_PREFS`）。补齐 `vlc` / `download` 四语教程页；升级 `/admin/invitees` 为原生 `<dialog>` 确认与多语邀请链接/欢迎文案生成器（保留全部 CSP/nonce/CSRF/无 `innerHTML` 约束）。
- **后续剧集规划与管线准备（#18–#21）**：
  - 3(a) `kai-xin-su-di` 41–100（#19）：新增 `pipeline/multi/fetch_playlist_tsv.py` 与单测；公开目录仍保持 40 集，待私有数据构建完成后切换。
  - 3(b) `wo-men-yu-e-de-ju-li`（#20）：`text-only` 模式，在 `common.py`、`ingest_srt.py`（UTF-8/UTF-16/Big5/GB18030 + 懒加载 `pypinyin`）、`textmatch.py`、`translate_lines.py`、`extract_phrases_multi.py` 完成台湾繁体中文支持及离线单测；公开目录暂未提前启用。
  - 计划中（#21）：魁北克法语剧（首选 *M'entends-tu?*）与西班牙本土西语剧（首选 *Paquita Salas*）规划已写入 `docs/ROADMAP-NEXT-SHOWS.md`。

## 受邀人管理入口 /admin/invitees (2026-11-30) — 已部署（2026-11-30 17:36 UTC+7）

- **代码**：PR #12 squash-merged → `f30b0e6`（2026-11-30 UTC+7）。测试 79/79，check-no-private ok，workerd 本地冒烟通过；Claude Code (claude-opus-5-5, high) 复核 approve。PR #13 → `67fd006` 填入 `ADMIN_ACCESS_AUD`。
- **名单唯一来源**：Access 可复用策略「TV study: Alan + Linh via Google」（`TV_POLICY_ID`）的 include email 规则；Worker 不存名单，`USER_PREFS` 只管显示。该策略还挂在孤立的「TV study private (preview)」应用上（删除须 Alan 明确批准）。
- **Access（2026-11-30 已建）**：应用「TV study invitee admin」`tv.alanzhu.dev/admin`（Google 登录、auto-redirect、Cookie path attribute、会话 1h），只关联新可复用策略「TV study invitee admin: Alan only via Google」（include 仅 Alan，require Google 登录方式）。共享 TV study 策略未改（include 数 2、updated_at 未变）。
- **线上检查（部署前，旧 Worker 版本）**：`/` 200；`/private/data/index.json` 302 → Access；`/admin/invitees`、`/admin/invitees/list` 302 → Access。
- **部署记录（2026-11-30 17:36 UTC+7）**：Alan 按文档自建账户级 API token（verify = active，可读共享策略；具体权限范围未逐项核对），由他存 1Password。Worker secrets `CF_ACCESS_API_TOKEN`、`ADMIN_EMAIL`（取自管理员策略，未打印）已设置，`USER_PREFS` 保留。`npx wrangler deploy` 从 main `e8c79cf` 部署（静态资源无变化）→ Version **a9278f24-8edf-4859-8296-339c2cafc02c**。中间两个版本 a0ca6365 / 5f57dc7c 是 `secret put` 产生的旧代码版本。回滚：`npx wrangler rollback d74768b1-a232-4d30-80a1-d223aa2edb03`（加管理入口前的版本），或删除 secret `CF_ACCESS_API_TOKEN` 让管理入口返回 503。
- **部署后验证（匿名 curl）**：`/` 200；`/private/data/index.json` 302 → Access；`/admin`、`/admin/invitees`、`/admin/invitees/list` 302 → Access；匿名 POST add 302。共享 TV study 策略 include 2、require 1、updated_at 未变。增删受邀人留给 Alan 登录后实测（未做）。token 未设到期日（verify 无 expires_on），建议 Alan 补设并定期轮换。
- 阶段：本地提交 ✓ / 已推送 ✓ / 已合并 ✓ / 已部署 ✓ / 已线上验证 ✓（匿名路径；管理员登录后的增删待 Alan 实测）。

## Gạo nếp gạo tẻ / Southern Vietnamese (2026-11-29) — live: 30 eps, 16,946 lines, 460 phrases with original-audio clips

- **Build result (2026-11-29):** 30/30 regular episodes (the 2 "Tập Đặc Biệt" specials excluded; eps 31–109 of part 1 are only on paid VieON and are not used). vi text = our Whisper large-v3-turbo ASR of the official audio + LLM proofread (YouTube auto captions as a second hypothesis; Southern wording kept: khui vô, nè, nha); zh machine-translated; no en. 16,946 lines (all have vi and zh), 460 phrase cards (13–19 per episode), 460 clips. Spot check: ASR text per minute compared with the YouTube auto captions found no stretch where speech was missed (unlike 欢乐颂, whose Whisper pass failed on background music); EP26 once hung in a decoder loop and was redone with a per-episode timeout. Proofread/translate ran on Codex gpt-6-luna and Claude haiku. Source: Búp Phê Phim, VieON's promotion channel — shown on the show page. Levels are a CEFR-style heuristic.
- Vietnamese gets a second show: `gao-nep-gao-te` 《Gạo nếp gạo tẻ》 (糯米饭与籼米饭, *Sticky Rice, Plain Rice*), a Southern (Nam bộ) family drama, `kind: "multi"`, `youtube-official`, the vi **long-track Southern add-on** (the planned catalog entry became the real show). 《Về nhà đi con》 stays the vi short-track pick and Northern core; its own app (kind `vn`, `/private/data`) is untouched. The vi language page lists both shows; the vi long outline (shown on the Gạo nếp gạo tẻ long page) is Về nhà đi con years 1–5 (now) + Gạo nếp gạo tẻ eps 1–30 from year 2 (now). No first-run year is shown (not verified).
- **Source:** YouTube channel 「Búp Phê Phim」 (VieON's promotion channel; titles say VieON exclusive), playlist `PLZPkkmIqC4oicCyGb9hdYcCXeRa-QJN-g`. Items 1–30 = Phần 1 episodes 1–30 (`site/shows/gao-nep-gao-te/episodes.json`: 30 YouTube IDs + durations); items 31–32 are two long “Tập Đặc Biệt” specials, excluded. Part 1 has 109 episodes; 31–109 are only on VieON (paid) and are **not used**. The show page says so (`sourceNote: "show.noteVieon"`, “30 of 109 episodes available free on the official channel”). Subtitle timings only match these uploads.
- **Subtitle method:** no human vi track exists; the YouTube vi track is auto-generated (rolling word-level json3, noisy). vi = our ASR, `asr_zh.py` **vi profile** (faster-whisper `large-v3-turbo` int8, `language="vi"`, VAD, beam 5, `condition_on_previous_text=False`, Vietnamese initial prompt, ffmpeg PCM via numpy) → `subs/<id>.vi.asr.json3`; then `proofread_zh.py` **vi profile**: the auto captions (deduplicated by `vi_text.auto_caption_cues`) are a second hypothesis; fixes mis-heard words, tone marks, names, punctuation; deletes hallucinations (Whisper's “Hãy subscribe cho kênh …” outros are also dropped by rule, `vi_text.is_boilerplate`) and loops; keeps Southern colloquial wording as spoken (vầy, hổng, nghen, ổng, bả, má …) → `subs/<id>.vi.json3` with a `proofread` block. zh = machine translation (`translate_lines.py`, names kept in Vietnamese). No en, no reading line. The episode page says vi is ASR + AI proofreading of the official audio and zh is machine-translated (`viAsr: true` → `ep.noteYoutubeVi`).
- **Cards:** CEFR-style A1–C2 bands as a heuristic (the vn app's levels 1/2/3 are "learn in week 1 / month 1 / later" flags tied to its categories, not a difficulty scale, so the multi-show CEFR convention is used). Explanations in zh only, for a Mandarin native with a Northern base: tones (hỏi/ngã merge in the South), classifiers, Southern vs Northern words. Phrase ↔ line matching is diacritic-exact but case/space/punctuation tolerant, whole syllables, old/new tone placement folded (`textmatch.norm(…, "vi")`).
- Reader: vi is the target line (always shown, even with `hideLangs: ["vi"]`, which hides vi only as a translation), zh the translation; SRT vi+zh.
- Pipeline order (WORK = `/workspace/tvshows-work/multi/gnt`, Python `/home/box/venvs/ytdlp/bin/python`): `asr_zh.py` → `proofread_zh.py` → `ingest_youtube_json3.py` → `translate_lines.py` → `extract_phrases_multi.py` → `cut_clips_cues.py` → `build_show_data.py`. Not run in this branch.

## 愛·回家之開心速遞 / Cantonese (2026-11-29) — live: eps 1–40, 14,017 lines, 612 phrases with original-audio clips

- **Build result (2026-11-29):** 40/40 episodes of playlist items 1–40. yue text = SenseVoice ASR + codex gpt-6-luna proofread (Whisper was unusable on this audio); jyutping by rule (ToJyutping) on all 14,017 lines and 612 cards; zh = the official zh-HK written subtitle converted to simplified (a few lines with no official cue got LLM zh); vi machine-translated. 91 lines are official-subtitle-only (ASR missed the speech: zh/vi only, no card). Levels are a heuristic. Source caveat: official TVB channel; its description says the videos are for YouTube viewing, so the site links to the official playlist and keeps clips/data private behind Access. Episodes 41–100 of playlist 1–100 not built.
- Cantonese (`yue`) flips from placeholder to ready with `kai-xin-su-di` 《愛·回家之開心速遞》 (TVB sitcom, *Come Home Love: Lo and Behold*), `youtube-official`, the yue short-track pick (long outline: episodes 1–40 now → 41–100 planned). **Batch 1 = playlist items 1–40** (`site/shows/kai-xin-su-di/episodes.json`: 40 YouTube IDs + durations); items 41–100 of the playlist are a documented future batch (append rows 41–100 to `playlist.tsv`, run the same steps with `--only 41-100`, then `episodes_public.py` and set `episodes`/`batch` in `site/lib/catalog.js`). No first-run year is shown (not verified).
- **Source + licence caveat:** TVB's own official YouTube channel “TVB Sitcom” (TVB Anywhere Ltd, “TVB 完整版劇集”, 粵語中字), playlist `PLQfkll4IskLODYWs51o0W8tJqx6PR3581` “愛·回家之開心速遞 1-100 (粵語中字)”. TVB's channel description says the videos are for viewing on YouTube, so the site only links to the official playlist for viewing (`sourceNote: "show.noteTvb"` on the show page); lines, SRTs and clips are private study material behind Access only. Subtitle timings only match these uploads.
- **Subtitle method:** the audio is spoken Cantonese but the official `zh-HK` track is WRITTEN standard Chinese (粵語中字), so: yue = our ASR, `pipeline/multi/asr_yue.py` (FunASR SenseVoiceSmall `language="yue"` + fsmn-vad, runs in `/home/box/venvs/funasr`; Whisper hallucinates on this audio), OpenCC `s2hk` + small HK fix-ups (係/搵/鍾意/晒), cues timed from the VAD segments (no timestamps inside a segment: split at punctuation, time by character count, ≤ ~8 s) → `subs/<id>.yue.asr.json3`; then `proofread_zh.py` with the **yue profile** (overlapping official zh-HK lines as context for names/meaning; keeps spoken Cantonese, HK traditional characters, deletes event tags/noise; a reply that just copies a written official line is rejected) → `subs/<id>.yue.json3` with a `proofread` block. jp = jyutping by rule (ToJyutping, per line and per phrase card; polyphones may be wrong). zh = official zh-HK converted with OpenCC `t2s`, attached by maximum time overlap (in order, each official cue once, several may join one yue line); yue lines with no official cue keep zh empty and `translate_lines.py` fills zh (Cantonese → Mandarin) and vi. The episode page says yue is ASR + AI proofreading, zh is the official written subtitle (simplified, a free translation, not word-for-word), vi machine-translated.
- **Levels are a heuristic:** Cantonese has no HSK; cards use CEFR-style A1–C2 bands estimated for a Mandarin native learning Cantonese. Card explanations (zh first, short vi) contrast Cantonese with Mandarin (佢/唔/咁, 㗎/啦/喎/咩, 嘅/咗/緊).
- Pipeline order (WORK = `/workspace/tvshows-work/multi/hks`): `asr_yue.py` (funasr venv) → `proofread_zh.py` → `ingest_youtube_json3.py` → `translate_lines.py` (default `--langs zh,vi`) → `extract_phrases_multi.py` → `cut_clips_cues.py` → `build_show_data.py` (all but the first with `/home/box/venvs/ytdlp/bin/python`). Not run in this branch.

## 欢乐颂 ASR switch to SenseVoice (2026-11-29) — data built with it
- faster-whisper `large-v3-turbo` hallucinated multilingual garbage on this show's BGM-heavy episodes and missed ~50 % of the dialogue (EP38: 49 usable cues in ~40 min). SenseVoiceSmall (FunASR, fsmn-vad, `language="zh"`) gave clean text on the same audio at RTF ~0.04 on CPU.
- New `pipeline/multi/asr_sensevoice.py` (same CLI/output as `asr_zh.py`; VAD segments merged, one SenseVoice call per batch of segments, tags/audio events dropped, OpenCC t2s, cues split at punctuation with time by character count, ≤ 8 s) + stdlib-only `pipeline/multi/sv_text.py` (generic; the Cantonese `yue_text.py` on `feat/hk-sitcom` duplicates it and should reuse it later). `SHOWS["huan-le-song"]["asr"] = "sensevoice"`; `asr_zh.py` refuses that show unless `--allow-whisper`.
- Run: `setsid nohup env OMP_NUM_THREADS=4 /home/box/venvs/funasr/bin/python pipeline/multi/asr_sensevoice.py huan-le-song /workspace/tvshows-work/multi/ode --threads 4 --wait > asr_sv.log 2>&1 &` (existing Whisper `*.zh-Hans.asr.json3` need `--force` or removal; `proofread_zh.py` redoes episodes whose ASR hash changed).
- `proofread_zh.py`: a reply without a list under `t` (e.g. `{"error": ...}`) is retried twice, then the run stops with the checkpoint at that batch. `*.partial.json` is git-ignored and flagged by `scripts/check-no-private.sh`.

## 欢乐颂 1 / Ode to Joy (2026-11-29) — live: 42 eps, 26,906 lines, 620 phrases with original-audio clips

- **Build result (2026-11-29):** 42/42 episodes (SenseVoice ASR 534–732 cues per episode, then LLM proofread via codex gpt-6-luna low, vi via the same; `claude` CLI auth had expired mid-run). 26,906 lines, every zh line has vi; 620 phrase cards, 620 clips. English official track exists as a real full track for about half the episodes (EP01–05, 11, 14, 18, 23, 24, 26, …); the other uploads have none or a stub (few cues), so en is empty/partial there. An earlier Whisper pass was discarded (garbage / ~50% of dialogue missing on BGM-heavy episodes).
- **Source + licence caveat (also shown on the show page):** licensed distributor channel 「大劇獨播MZTV」 (正版授權, 南京美臻文化传播有限公司), not 正午阳光's own channel; used because the 正午阳光 playlist is geo-blocked in Vietnam. Audio clips and text stay private behind Access; if Alan objects to the MZTV source, remove `huan-le-song` from `catalog.js` and `site/private/shows/huan-le-song`.
- New zh show `huan-le-song` 《欢乐颂》 (2016, 42 eps), `youtube-official`, the zh **long-track pick** (long outline: 欢乐颂 1 years 1–2 → 都挺好 year-3 family module → 我们与恶的距离 planned Taiwan module); 都挺好 stays the short-track pick. Reader zh + pinyin + vi + en, HSK cards with zh+vi explanations (audience: Linh, Vietnamese native preparing HSK; Alan's `hideLangs: ["vi"]` hides the vi). Public list `site/shows/huan-le-song/episodes.json` (42 YouTube IDs + durations) committed.
- **Source + licence caveat:** videos are from YouTube channel 「大劇獨播MZTV」 (`UCNORTw_uosRNGgdEjwdHvuw`, playlist `PLkvG4EWPDB0lfkMGmz15BSt3I6O_8Dmki`, 未刪減版), a licensed distributor channel (“正版授權”, operated by 南京美臻文化传播有限公司), **not** the production company's own channel. The show page says so (`distributor: true` → `show.licensedNote`, playlist button 「授权频道播放列表」). Subtitle timings only match these uploads.
- **Subtitle method:** the upload's zh caption track is blank (timing only), so zh is our own ASR — `pipeline/multi/asr_sensevoice.py` (SenseVoiceSmall + fsmn-vad, FunASR, CPU, `subs/<id>.zh-Hans.asr.json3`; Whisper hallucinated on BGM-heavy episodes, see below) — then an LLM proofread, `pipeline/multi/proofread_zh.py` (~60 cues per `chat_json` call over subscription CLIs, with the overlapping official English cues as context for names/terms; removes hallucinated fragments, fixes punctuation; keeps cue count/order/timing, drops a cue only on an empty reply) → `subs/<id>.zh-Hans.json3` with a `proofread` block. `ingest_youtube_json3.py` only ingests proofread zh for `zhAsr` shows. en = official human track (own timing, attached by overlap); vi = `translate_lines.py huan-le-song WORK --langs vi` (zh line + official en as context). The episode page says zh is ASR + AI-proofread and vi is machine-translated.
- Pipeline order (WORK = `/workspace/tvshows-work/multi/ode`): `asr_sensevoice.py` → `proofread_zh.py` → `ingest_youtube_json3.py` → `translate_lines.py --langs vi` → `extract_phrases_multi.py` → `cut_clips_cues.py` → `build_show_data.py`. Not run in this branch; until it is, the show page shows the login card / empty episode data behind Access.

## Download tutorial (feat/download-tutorial, 2026-11-28)
- New public page `site/download.html` (how to save the official YouTube videos with Ghost Downloader 3 or SnapAny and pair them with our `.srt` in VLC), route `#/vi/ve-nha-di-con/download` (alias `#/download`), nav link 「下载视频」 and a 「怎么下载视频」 button on each part page; `site/vlc.html` links to it. Multi-show pages have no VLC/tutorial links, so none were added there.

## Spanish shows (feat/es-shows, 2026-11-28) — data built
- Spanish (Mexican / Latin-American baseline) is a ready language in the catalog: 《Club de Cuervos》 乌鸦俱乐部 S04 (12 eps, short-track pick, `2019 · S04`) and 《La casa de las flores》 花之家 S01–S02 (13 + 9 = 22 eps, long-track pick, `2018–2019 · S01–S02`). Text only, es + zh reader, CEFR cards, zh translations and explanations only (no Vietnamese). A Spain-Spanish show stays a planned later stage.
- Club de Cuervos S01–S03 have no Spanish subtitles on SubDL, so only S04 is included.
- New `pipeline/multi/fetch_subdl.py` (SubDL API; key from env `SUBDL_API_KEY` only, redacted everywhere). After the Codex review it also sanitises upstream names at every output, stores only opaque ids in `subdl-rejected.json`, charges budgets per HTTP attempt, falls through on 404/unreadable candidates, records inspected packs per episode, needs episode metadata for raw bodies, caps sizes, treats `seasonEpisodes` as authoritative, accepts only `--lang ES` and normalises CR-only SRTs. After the second Codex review it also drops unparseable URLs silently, rewrites legacy plain-path rejected caches as opaque ids on load, follows redirects itself (each hop charged, at most 3, https `*.subdl.com` only, bodies never read), checks a zip member's declared size and compression (stored/deflate only) before opening it, requires raw bodies to have an `.srt` name whose episode marker matches, and `episodes()` ignores SRTs outside `seasonEpisodes`. Lyric cleanup gap fixed on `fix/es-lyrics` (see below). Spanish SRT cleanup, ñ-preserving phrase matching and zh-only prompts in `pipeline/multi/*`.
- Data built (private, behind Access, not in Git): 《Club de Cuervos》 S04 12/12 eps, 12,221 lines, 180 phrases; 《La casa de las flores》 S01 13/13 + S02 9/9 = 22 eps, 10,925 lines, 332 phrases. SubDL's Spanish packs for La casa S02 hold only 9 episodes, and there is no Spanish S03 or S01–S03 (Cuervos) upstream; nothing from other sources was used. zh translations via subscription CLIs (Codex gpt-6-luna low 181 calls, Claude haiku 165 calls); no paid API. Public lists `site/shows/<id>/episodes.json` committed. Linh's `visibleLangs` (zh+en) keeps the Spanish card hidden for her; no `USER_PREFS` change needed.
- Deploy record: (operator)

## Spanish lyric cleanup (fix/es-lyrics, 2026-11-28) — code only, data not re-ingested
- `ingest_srt.py` (target `es` only; en/zh/fr/ja output unchanged): a cue with ♪ ♫ ♬ ♩ in any row is dropped whole, rows wrapped in `# … #` are dropped, `#` inside dialogue (`#Metoo`, `No. #20`) is kept.
- New `pipeline/multi/reindex_phrases.py SHOW WORK --old-gen BACKUP [--dry-run]`: after a `--force` re-ingest, re-points phrase `line` indexes by matching start/end/text against the backed-up old lines; drops cards whose cue is gone. No LLM, idempotent, JSON summary `{episode: {kept, dropped}}`.
- To apply: back up `gen/*.lines.json`, `ingest_srt.py SHOW WORK --force`, `reindex_phrases.py … --dry-run`, then without `--dry-run`, then `translate_lines.py` (only for lines whose text changed), `build_show_data.py`. Not run yet.

## Phase 2 ship (feat/ja-fr-shows)
Ready languages and shows (private data behind Access, not in Git):
- Vietnamese: 《回家吧，孩子》 82 parts / 1,239 phrases / 419 clips (unchanged).
- Chinese: 《都挺好》 46 eps / 37,184 lines / 658 phrases / 658 official-YouTube clips.
- English (text-only): 《Friends》 S01–S02 48/691; 《Seinfeld》 S01–S02 17/236 (S01E00 has no English subtitle upstream, skipped); 《Silicon Valley》 S01 8/114; 《Desperate Housewives》 S01 22/321 (S01E16 missing upstream, skipped).
- Japanese (text-only): 《逃げるは恥だが役に立つ》 S01 11/164 (zh translations only).
- French (text-only, France French baseline): 《Lupin》 Part 1 5/75 (zh translations only). Spanish and Cantonese stayed placeholders in this ship (Spanish: see above).

Per-user display (secret `USER_PREFS`, emails not in Git): Alan / defaults hide Vietnamese translations (`hideLangs: ["vi"]`); Linh sees Vietnamese translations on Chinese and English shows (`hideLangs: []`, visible languages zh+en, Vietnamese UI). Display only, not authorization.

LLM: `pipeline/llm.py` uses subscription CLIs by default (Claude Code `haiku`, Codex `gpt-6-luna`, rotating on rate limits). Paid DeepSeek/GLM APIs are off unless `LLM_ALLOW_PAID=1`. Phase-2 translation/phrases after the switch used the CLIs.

Review: Antigravity `agy --mode plan --model gemini-4-argon-high` on this batch found 0 blockers / 0 majors (review5); remaining minors were fixed in `54361cc`. `npm test` 47/47; `scripts/check-no-private.sh` ok.

## Deploy record (2026-11-28 19:20 Asia/Saigon, UTC+7)
- Merged PR #3 (`06be58d`). Preview Worker version `93b705fe-d67f-46e8-b1d5-a1070bf28d27`; production `2a325dfc-98ae-4593-b6aa-2132ce0231b2`. `USER_PREFS` secret updated on both (Alan hides vi translations; Linh does not). Anonymous `/` 200; `/private`, `/private/me.json`, `/private/shows/*` → 302 Access login on both hosts. Owner/Linh logged-in views not testable from this box.

## Multi-language pilot (feat/multilang-pilot)
- Ready languages: Vietnamese (回家吧，孩子), Chinese 《都挺好》 (official 正午阳光 YouTube, 46 eps: zh/pinyin/vi/en lines, 658 phrases with original-audio clips, bilingual SRTs) and English 《Friends》 S01–S02 (text mode: 48 eps, zh+vi translations, 691 phrases, no audio; timings are approximate). fr/ja/es/yue stay placeholders with planned picks (since then fr/ja/es and yue have shipped, see above).
- Access: separate policy "TV study: Alan + Linh via Google" on both TV Access apps (quota dashboard policy untouched).
- Worker `/private/me.json` gives per-user display defaults from secret `USER_PREFS` (display only, not authorization); Linh's profile defaults to zh+en with a Vietnamese UI.
- Review: Antigravity agy plan mode found 0 blockers in the final pass; earlier 4 major/15 minor fixed. DeepSeek translation/phrases only (no GLM).
- Prepared, not shipped: `pipeline/multi/fetch_tvsubtitles.py` plus Seinfeld and Silicon Valley configs (S1 SRTs fetched locally).


## Done
- Site is now a language picker at `#/`. Vietnamese (北越) is the only ready language: 《Về nhà đi con》回家吧，孩子, with a **12-week short track** (existing 84-day plan, `vndc:v1` progress kept) and a **5-year long track** (260 weeks, 6 stages: 立足 → 日常自如 → 社交与分寸 → 职场沟通 / Chilisin 工厂 IT → 接近母语听力 → 循环保持). Same 82 parts / 28,900 lines / 1,239 phrases / 419 clips.
- Placeholder language pages (“即将推出 / 剧集待选”) for 英语（美式）, 法语（加拿大）, 日语（东京标准音）, 西班牙语（美式/拉美）, 粤语（香港）. Catalog and hash routes in `site/lib/catalog.js` are built so a later language + show can be added without rewriting the shell. Legacy hashes (`#/plan`, `#/day/N`, …) still open the Vietnamese short track.
- UI refresh (warm paper, display serif, language/track cards) plus interactive motion: phrase-card flip/reveal, page transitions, progress-bar animation, hover tilt, scroll progress. `prefers-reduced-motion` turns all of that off. No heavy animation libraries; MotionHarness techniques only, not a copy of motionharness.top.
- Private assets are Worker static files behind Access (not in Git). Access apps and policies were not changed. `npm test`: 15/15 passed.
- Independent pre-deploy review: Antigravity CLI `agy --mode plan --model gemini-4-argon-high` (no quota rotation needed). Verdict was request-changes; blockers and majors were fixed before deploy (swapMain `fill:forwards` hiding `<main>`, flip-card keyboard/`inert`, track-switcher `aria-current`, 404 `ctx` pollution, cross-track SRS due cards, reveal-delay cap, in-page rerenders without full-page transitions). Supporting long-track text was authored in-repo; DeepSeek/GLM spend this pass: **US$0**.

## Numbers
- Parts: 82 (P06 via Whisper; the other 81 from YouTube auto captions).
- Subtitle / transcript lines: 28,900.
- Phrases: 1,239.
- Verified original-audio clips: **419**. Parts with no verified clip: P04, P07, P46.
- Short track: 12 weeks, 84 days, each part once.
- Long track: 260 weeks; first-pass deep weeks cover P01–P82 once; year 5 cycles the whole show.
- Earlier LLM pipeline (unchanged): 1,368 DeepSeek `deepseek-chat` calls, 0 GLM; about US$1.25 off-peak.

## Preview (retired 2026-11-29)
- The preview Worker and custom domain were deleted. Only production is live. There is no preview environment. Test locally with `wrangler dev`. Removing the orphaned preview Access app requires Alan's explicit approval.
- Before retirement, the preview Worker was `language-learning-with-tv-shows-preview`. Version ID: `0cea8dfa-e242-4d18-ac38-460b82d69bae` (2026-11-28 06:28 UTC+7).
- Anonymous checks before retirement: `/` → 200 (title 看剧学语言); `/app.js`, `/lib/catalog.js`, `/styles.css` → 200; `/private` and `/private/data/index.json` → 302 to `alaninsights.cloudflareaccess.com` (preview Access AUD).

## Production
- URL: https://tv.alanzhu.dev/
- Worker `language-learning-with-tv-shows`. Version ID: `5be4defe-3578-4833-92dd-a264a4b650cb` (2026-11-28 06:30 UTC+7). Uploaded 629 new or modified assets, including the 419-clip `site/private` tree (production had been the pre-rebuild site). ACCESS_AUD is the existing “TV study private” app.
- Anonymous checks (browser User-Agent): `/` → 200 (title 看剧学语言, description lists the placeholder languages); `/app.js`, `/lib/catalog.js`, `/styles.css` → 200; `/private`, `/private/`, `/private/data/index.json` → 302 to `alaninsights.cloudflareaccess.com/cdn-cgi/access/login/tv.alanzhu.dev` with production Access AUD `7ced6fd4…`.

## Stages
| Stage | State |
| --- | --- |
| Local commit | done (`d77b384666b57cdb0b64b0cc792a150e93c03077`) |
| Pushed to `plan/ve-nha-di-con` | done |
| Merged | done — PR #1 merge commit `00fce0dc354c33fcb80aeae8ca5182ca03ad0323` (06:29 UTC+7) |
| Preview deployed | done — version `0cea8dfa-e242-4d18-ac38-460b82d69bae` |
| Preview verified | done — anonymous `/` 200 and `/private` 302 |
| Production deployed | done — version `5be4defe-3578-4833-92dd-a264a4b650cb` |
| Production verified | done — anonymous `/` 200 and `/private` 302 to “TV study private” |

## Next
- When Alan picks shows for the other languages, add a show record in `catalog.js` and run the pipeline into that show’s private data prefix.
- Optional quality pass on P04, P07, P46 (no verified clips); export/import of per-browser progress.

## Deploy record (2026-11-28)
- Preview `b8893249-847e-4300-9a94-69b90e250fa5`, production `c62cf161-d39f-4403-b94c-6baa08d88a81` (main 8a62627). `USER_PREFS` secret set on both workers. Anonymous `/` 200; `/private`, `/private/me.json`, `/private/shows/*` → 302 Access login. Owner/Linh logged-in views not testable from the box.

## Deploy record: Spanish (2026-11-28 ~21:30 Asia/Saigon, UTC+7)
- Merged PR #4 (`09dabfd`). Preview Worker version `ed3a51df-7e13-40a6-8e5d-ea6cf01a454c`; production `be3a7da1-f357-49e3-a6d0-9be5c65fbeb9`. Anonymous `/` and `/shows/<id>/episodes.json` 200; `/private/me.json` and `/private/shows/<id>/...` → 302 Access login on both hosts. Owner/Linh logged-in views not testable from this box.

## Spanish lyric cleanup (2026-11-28)
- Re-ingested both Spanish shows: Club de Cuervos 12,180 lines (was 12,221), La casa de las flores 10,875 (was 10,925); 180 and 331 phrase cards; all lines keep their zh translation (no LLM re-run); no ♪/#-lyric lines remain.
- Known hardening gaps in the offline `fetch_subdl.py` (Codex review 4, not fixed; the fetch already ran on real data and was validated by episode/line counts and Spanish checks): raw bodies with a conflicting top-level filename or a redirect to another episode's basename; legacy path-wide rejection entries from an earlier commit are not versioned; a body containing the active key is not rejected; `reindex_phrases.py` matches by start/end/text and is ambiguous only if two cues share both timestamps.

## DH S01E16 and multi-show tutorial links (2026-11-28)
- Desperate Housewives S01E16 "The Ladies Who Lunch" added from a SubDL English pack (non-HI srt, promo title cue removed): 587 lines (zh+vi translations), 15 phrase cards; the show now has 23/23 episodes of S01 and 336 cards. Study episode numbers after E16 shift by one.
- VLC and download tutorial buttons now appear on multi-show show and episode pages (zh and vi labels).
