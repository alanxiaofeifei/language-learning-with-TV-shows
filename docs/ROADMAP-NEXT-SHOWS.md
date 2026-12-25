# 后续剧集开发规划（Roadmap）

本规划覆盖当前四个后续内容模块，追踪于 GitHub Issues [#18](https://github.com/alanxiaofeifei/language-learning-with-TV-shows/issues/18)、[#19](https://github.com/alanxiaofeifei/language-learning-with-TV-shows/issues/19)、[#20](https://github.com/alanxiaofeifei/language-learning-with-TV-shows/issues/20)、[#21](https://github.com/alanxiaofeifei/language-learning-with-TV-shows/issues/21)。

> **硬性原则**：所有受版权保护的剧集台词、双语 SRT 与原声片段仅保存在被 `.gitignore` 忽略的 `site/private/` 中（经 Cloudflare Access 保护）；Git 仓库仅存放公开代码、公开集数/YouTube ID 列表及原创教学说明。未完成私有数据构建与验收前，不在 `site/lib/catalog.js` 中提前公开空剧集或调高集数。

---

## 3(a). 《愛·回家之開心速遞》第 41–100 集（粤语第二批 · #19）

- **剧集 ID**：`kai-xin-su-di`（已有 `youtube-official` + `yueAsr`）
- **来源**：TVB 官方 YouTube 频道 **TVB Sitcom**（TVB Anywhere Ltd），播放列表 `PLQfkll4IskLODYWs51o0W8tJqx6PR3581`（“愛·回家之開心速遞 1-100 (粵語中字)”）
- **版权说明**：沿用 `sourceNote: "show.noteTvb"`，站点仅链接到官方播放列表观看，台词/SRT/原声片段均留在 `site/private/`
- **当前状态**：
  - 已完成：播放列表增量合并工具 [`pipeline/multi/fetch_playlist_tsv.py`](../pipeline/multi/fetch_playlist_tsv.py) 及离线单元测试。
  - 待完成：在具备 `yt-dlp`、`ffmpeg`、FunASR（`/home/box/venvs/funasr/bin/python`）与 LLM 订阅 CLI（或授权 API）的环境中执行第 41–100 集数据构建。

### 执行步骤与命令

设工作目录 `WORK=/workspace/tvshows-work/multi/hks`，主环境 `PY=/home/box/venvs/ytdlp/bin/python`，FunASR 环境 `FUNPY=/home/box/venvs/funasr/bin/python`：

```bash
# 1. 拉取播放列表第 41-100 项，增量合并至 playlist.tsv（保留原有 1-40）
$PY pipeline/multi/fetch_playlist_tsv.py kai-xin-su-di "$WORK" \
  --playlist PLQfkll4IskLODYWs51o0W8tJqx6PR3581 --from 41 --to 100

# 2. 下载第 41-100 集官方音频与官方书面中文字幕 zh-HK（仅处理缺失项）
yt-dlp --no-overwrites --write-sub --sub-langs zh-HK --sub-format json3 \
  -f bestaudio[ext=m4a]/bestaudio \
  -o "$WORK/audio/%(id)s.%(ext)s" \
  --print-to-file "%(id)s" "$WORK/batch2.ids" \
  --playlist-items 41-100 \
  "https://www.youtube.com/playlist?list=PLQfkll4IskLODYWs51o0W8tJqx6PR3581"
# 若字幕单独存放，将 *.zh-HK.json3 移入 $WORK/subs/

# 3. 粤语 ASR（SenseVoiceSmall + fsmn-vad，建议 setsid nohup）
setsid nohup env OMP_NUM_THREADS=4 "$FUNPY" pipeline/multi/asr_yue.py kai-xin-su-di "$WORK" \
  --only 41-100 --threads 4 --wait > "$WORK/asr_b2.log" 2>&1 &

# 4. LLM 校对粤语口语（以官方 zh-HK 作语境参考，不改写为书面语）
LLM_USAGE_LOG="$WORK/usage_b2.jsonl" \
  setsid nohup "$PY" pipeline/multi/proofread_zh.py kai-xin-su-di "$WORK" \
  --only 41-100 --batch 60 > "$WORK/proofread_b2.log" 2>&1 &

# 5. 对齐官方书面中文 + 规则标注粤拼 ToJyutping
"$PY" pipeline/multi/ingest_youtube_json3.py kai-xin-su-di "$WORK" --only 41-100

# 6. 补齐缺失普通话译文与越南语译文
LLM_USAGE_LOG="$WORK/usage_b2.jsonl" \
  "$PY" pipeline/multi/translate_lines.py kai-xin-su-di "$WORK" --only 41-100

# 7. 提取 ~15 条/集粤语口语表达卡片
LLM_USAGE_LOG="$WORK/usage_b2.jsonl" \
  "$PY" pipeline/multi/extract_phrases_multi.py kai-xin-su-di "$WORK" --only 41-100

# 8. 切分原声片段（<= 7s，mono 64kbps mp3）
"$PY" pipeline/multi/cut_clips_cues.py kai-xin-su-di "$WORK" --only 41-100

# 9. 重建私有站点数据 & 更新公开集数清单
"$PY" pipeline/multi/build_show_data.py kai-xin-su-di "$WORK"
"$PY" pipeline/multi/episodes_public.py kai-xin-su-di "$WORK"
```

### 资源与调用估算（第 41–100 集，共 60 集）
- **音频时长**：约 60 集 × 22 分钟 ≈ 22 小时（`m4a` 下载约 1.2–1.5 GB）。
- **CPU ASR（SenseVoiceSmall）**：按第 1–40 集 RTF ≈ 0.04 估算，4 核 CPU 约 50–60 分钟。
- **LLM 调用估算**：
  - `proofread_zh.py`：约 350 句/集 ÷ 60 句/批 ≈ 6 批/集 × 60 ≈ **360 次**
  - `translate_lines.py`：约 350 句/集 ÷ 80 句/批 ≈ 4.5 批/集 × 60 ≈ **270 次**（官方 `zh-HK` 已覆盖大部分 `zh`，主要翻译 `vi`）
  - `extract_phrases_multi.py`：1 次/集 × 60 = **60 次**
  - 合计约 **690 次** `chat_json` 调用。

### 上线前验收与回滚
1. 更新 `site/lib/catalog.js`：`episodes: 100`, `batch: { from: 1, to: 100, total: 100 }`。
2. 更新 `site/lib/show-curriculum.js`：`LONG_OUTLINES.yue` 第二阶段切换为 `status: "now"`（指向 `1–100`），同步更新 `site/lib/i18n.js` 对应说明与 `tests/catalog.test.js`、`tests/show-curriculum.test.js`。
3. 检查 60 集均含有效 `zh-HK` 官方字幕、粤拼无异常空白、抽查 3 集原声片段与字幕对齐。
4. 运行 `npm test` 与 `bash scripts/check-no-private.sh` 通过后再部署。
5. 回滚：保留第 1–40 集时的 `site/private/shows/kai-xin-su-di/` 备份与 Worker 上一版本 ID，必要时 `npx wrangler rollback`。

---

## 3(b). 台湾中文模块《我們與惡的距離》（2019 S01 · #20）

- **剧集 ID**：`wo-men-yu-e-de-ju-li`
- **模式**：`text-only`（只提供文字材料，无音频/视频/原声片段）
- **为何不用 YouTube 官方模式**：公視（PTS）YouTube 频道仅提供预告与片段，未公开完整 10 集正片；正版观看渠道为 **公視+ / CATCHPLAY+ / HBO Max / Prime Video**（视地区而定），由学习者使用自己的正版来源观看。
- **教学设计**：
  - 原文保留台湾繁体中文（`zhScript: "zh-Hant-TW"`），前端使用 `lang="zh-Hant-TW"` 让浏览器选取合适字形与字体。
  - 提供拼音行（`py`，`pypinyin` 自动标注）与北越自然口语越南语翻译（`vi`）。
  - 用语卡分级采用 **HSK 5–6 / HSK 7-9**，聚焦新闻媒体、法律、心理健康与社会议题；`explain_zh` / `explain_vi` 明确对比**台湾用语与大陆普通话**（例如 `品質/质量`、`計程車/出租车`、`影片/视频`、`軟體/软件`、`思覺失調症`、`復健/康复`、`公投`）。
- **当前状态**：
  - 已完成：
    - `pipeline/multi/common.py` 注册 `wo-men-yu-e-de-ju-li`
    - `pipeline/multi/ingest_srt.py` 支持中文 SRT（UTF-8/UTF-16/Big5/GB18030、保留繁体、去除音效括号标注、懒加载 `pypinyin`）
    - `pipeline/multi/textmatch.py` 扩展繁体中文标点清洗与异体字匹配折叠（`臺/台`、`裡/裏` 等，仅用于匹配，不改显示）
    - `pipeline/multi/translate_lines.py` 与 `extract_phrases_multi.py` 支持 `zh-Hant-TW` 提示词与汉越音人名规则
    - `site/multi.js` 支持 `show.script` 覆盖 `lang` 属性
    - `tests/python/test_pipeline_tw_and_playlist.py` 离线单元测试
  - 待完成：准备 10 集繁体中文字幕（`S01E01.zh.srt`–`S01E10.zh.srt`）并运行管线构建私有数据。

### 执行步骤与命令

设工作目录 `WORK=/workspace/tvshows-work/multi/wmyedjl`，Python 环境 `PY=/home/box/venvs/ytdlp/bin/python`（含 `pypinyin`）：

```bash
# 0. 将 10 集台湾繁体中文 SRT 放入 $WORK/srt/（命名 S01E01.zh.srt .. S01E10.zh.srt）
mkdir -p "$WORK/srt"

# 1. 导入 SRT 并生成拼音
"$PY" pipeline/multi/ingest_srt.py wo-men-yu-e-de-ju-li "$WORK"

# 2. 翻译越南语行（zh -> vi，保留台湾背景，人名使用汉越音）
LLM_USAGE_LOG="$WORK/usage.jsonl" \
  "$PY" pipeline/multi/translate_lines.py wo-men-yu-e-de-ju-li "$WORK" --langs vi

# 3. 提取 ~15 条/集 HSK 5-9 卡片（含台湾/大陆用语对比 + 中越讲解）
LLM_USAGE_LOG="$WORK/usage.jsonl" \
  "$PY" pipeline/multi/extract_phrases_multi.py wo-men-yu-e-de-ju-li "$WORK" --n 15

# 4. 构建私有数据与公开集数列表
"$PY" pipeline/multi/build_show_data.py wo-men-yu-e-de-ju-li "$WORK"
"$PY" pipeline/multi/episodes_public.py wo-men-yu-e-de-ju-li "$WORK"
```

### 上线激活清单（私有数据就绪后）
1. 在 `site/lib/catalog.js`：
   - 将 `wo-men-yu-e-de-ju-li` 加入 `LANGUAGES` 中 `zh.shows`，并从 `zh.planned` 移除。
   - 在 `SHOWS` 新增 `wo-men-yu-e-de-ju-li`（`kind: "multi"`, `language: "zh"`, `source: "text-only"`, `script: "zh-Hant-TW"`, `episodes: 10`, `year: "2019 · S01"`, `langs: ["zh", "py", "vi"]`, `levels: "HSK"`, `tracks: ["short", "long"]`）。
2. 在 `site/lib/show-curriculum.js`：`LONG_OUTLINES.zh` 第三项设 `showId: "wo-men-yu-e-de-ju-li"`, `status: "now"`。
3. 更新 `tests/catalog.test.js`、`tests/show-curriculum.test.js` 与 `docs/STATUS.md`，运行 `npm test` 与 `bash scripts/check-no-private.sh` 后部署。

### 资源估算（10 集 × ~52 分钟）
- LLM 调用估算：约 600–800 句/集 ÷ 80 ≈ 9 批/集 × 10 = **90 次翻译** + **10 次用语卡提取** ≈ **100 次** `chat_json` 调用。

---

## 计划中：魁北克法语剧（Québec French · #21）

- **定位**：接在 *Lupin*（法国法语入门）之后的长期路线魁北克法语模块（`language: "fr"`, `source: "text-only"`, `target: "fr"`, `langs: ["fr", "zh"]`, `levels: "CEFR"`）。
- **候选剧集评估**：
  1. **首选推荐：*M'entends-tu?*（《你能听见我吗？》）S01（10 集 × ~42 分钟）** — 蒙特利尔当代生活对话，口语自然真实，节奏适中，国际正版渠道相对容易获取（Netflix / Télé-Québec）。
  2. **备选：*Les Beaux Malaises*（《尴尬日常》）** — 家庭喜剧、短集数，魁北克日常口语与习语密度高（需确认法语字幕可获取性）。
  3. **进阶备选：*Série Noire*** — 节奏较快、俚语较重，适合 B2 以上进阶阶段。
- **教学重点（相对法国法语）**：
  - 语音与缩读提示（`tu` 词尾塞擦音、元音变化、口语缩读 `t'as`、`ch'uis`、`y'a`）
  - 疑问句后缀 `-tu`（如 `T'aimes-tu ça?`）
  - 常见魁北克词汇对照法国法语（`char / voiture`、`blonde / copine`、`magasiner / faire du shopping`、`déjeuner / petit-déjeuner`）
  - 礼貌程度与宗教来源感叹词（*sacres*）仅作理解注释、标明语气轻重
- **接入步骤**：复用现有 `ingest_srt.py`（`fr` 已支持方括号舞台提示清洗）→ `translate_lines.py`（`zh`）→ `extract_phrases_multi.py`（`CEFR` + 魁北克/法国对比 `audience`）→ `build_show_data.py`。

---

## 计划中：西班牙本土西语剧（Peninsular / Spain Spanish · #21）

- **定位**：接在墨西哥西语（*La casa de las flores*、*Club de Cuervos*）之后的西班牙本土西语模块（`language: "es"`, `source: "text-only"`, `target: "es"`, `langs: ["es", "zh"]`, `levels: "CEFR"`）。
- **候选剧集评估**：
  1. **首选推荐：*Paquita Salas* S01–S02（5 + 5 = 10 集 × ~30 分钟）** — 马德里当代口语、娱乐圈与职场对话，喜剧节奏好，单集短、适合跟读与精读（Netflix）。
  2. **备选：*El Ministerio del Tiempo* S01（8 集 × ~70 分钟）** — RTVE 官方制作，咬字清晰，历史与现代用语兼顾（但单集较长，需拆解学习日）。
- **字幕获取计划**：
  - 配置 `subdlTmdbId` / `subdlSeasons` / `seasonEpisodes` 后使用现有 `pipeline/multi/fetch_subdl.py --lang ES --dry-run` 先核验 SubDL 上非 HI 的西班牙语字幕覆盖率与地区用词（确认包含 `vosotros` 等本土特征，避免混入拉美字幕包）。
- **教学重点（相对墨西哥西语）**：
  - 代词与动词变位：`vosotros / os` 与 `ustedes` 的区别
  - 语音：`distinción`（`z` 与 `e/i` 前的 `c` 读 `/θ/`，与 `s` 区分）对比拉美 `seseo`
  - 高频用词对照：`coche / carro`、`ordenador / computadora`、`móvil / celular`、`vale / órale`、`tío/tía / güey`
- **接入步骤**：复用现有 `fetch_subdl.py` → `ingest_srt.py`（保留 `ñ`、歌词与舞台提示清理已就绪）→ `translate_lines.py`（`zh`）→ `extract_phrases_multi.py`（`CEFR` + 西班牙/墨西哥对比 `audience`）→ `build_show_data.py`。
