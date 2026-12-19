# tvshows-work 本地工作记录归档

2026-12-19 清理共享电脑 `/workspace` 前，将 `/workspace/tvshows-work/` 顶层及 `invitee-admin-logs/`、`pr11-logs/`、`research/`、`tutorial/` 中的小型文本文件（笔记、brief、审查记录、脚本、部署日志，共 63 个）按原相对路径归档到此。

未入库：`research/multilang-2026-11-28.md`（含个人邮箱）、`shots/` 截图、`invitee-admin-17be0a7cbd3f.bundle`（对应提交已在远端分支 `feat/invitee-admin`）。

## 私有音频、字幕与切片存放位置（Google Drive）

版权音频、字幕和私有切片不入 Git，转存到 Google Drive：

- 目标目录：`Google Drive / GrokBot-Archive-2026-12-19 / tvshows /`
- 文件夹链接（仅 Alan 的 Google 账号可见）：https://drive.google.com/drive/folders/133aYM1wwo73qtLO_sPQRi2oxL1xD2rdb
- `site/private/`（154 MB）→ `tvshows-site-private-20261219.tar.gz`（96.5 MB）：https://drive.google.com/file/d/1KlhG5lytTErP3NMta6-X4LtulW2B-SNC/view?usp=drivesdk
  - SHA-256：`c2d73ac9f2ae169181e1a3af6600cdd1b9e7ef0f77c5176c49e943ff52e1967f`
  - 状态：**已上传并核实**（2026-12-19，Drive 上文件大小 101,136,981 字节，与本地一致）。
- `/workspace/tvshows-work/`（约 11 GB，含 `venhadicon/`、`multi/` 的 YouTube 整集原声音频及中间文件）→ 已转存到 Google Drive 子目录 `GrokBot-Archive-2026-12-19/tvshows/tvshows-work`：https://drive.google.com/drive/folders/1ZLbnU7_78IPRXUd4bW54_ONn5p1RGNqw （仅 Alan 的 Google 账号可见）。
  - 状态：**已上传并核实**（2026-12-19 UTC+7）。Drive 目录中 115 个分卷 `tvshows-work-20261219.tar.part-000` – `tvshows-work-20261219.tar.part-114` 全部存在、无缺号、无重名；每个分卷大小与本地一致，合计 **10,825,584,640 字节**；`MANIFEST-90m.txt` 与 `SHA256SUMS-90m.txt` 下载后 SHA-256 与本地一致。本地分卷 `sha256sum -c` 全部通过，拼接后 tar 的 SHA-256 与清单一致。
  - 分卷：每个 90 MiB（94,371,840 字节），最后一个 `part-114` 为 67,194,880 字节（约 64.1 MB）。归档为未压缩 tar，源目录 6,761 个文件、342 个目录。
  - 清单 [MANIFEST-90m.txt](https://drive.google.com/file/d/1448ciYZRDRLZcGNBk8mCuV4GeoYcfyLk/view)（内容说明、各分卷字节数、恢复步骤）
  - 校验 [SHA256SUMS-90m.txt](https://drive.google.com/file/d/1HZsdUDzbcL4wu0utQlRfyQf6zb2DpYMm/view)（115 个分卷各自的 SHA-256）
  - 拼接后 tar 的 SHA-256：`4c3f8d65c2b25dfec13963b30229278cad634e2149daca79318937979260e3d5`
  - 注意：同一 Drive 目录里可能还留有旧 500 MiB 分卷方案的 `MANIFEST.txt` / `SHA256SUMS.txt`，它们对应的是已被替换的分卷，恢复时**不要使用**，只用以 `-90m` 结尾的两个文件。

  归档内容（按 `MANIFEST-90m.txt`）：

  | 路径 | 大小 | 文件数 | 内容 |
  |---|---|---|---|
  | `venhadicon/` | 4.7G | 1,586 | 《Về nhà đi con》82 集：`audio/` 82 个整集 m4a（4.5G）、`subs/` YouTube 字幕 json3/json（246 个）、`gen/` 生成的 SRT/JSON 与 419 个 mp3 切片、`clips/`、`sample/`、`test/`、下载日志与播放列表 tsv |
  | `multi/` | 5.5G | 5,104 | 多语种剧集处理：`dtt/` 1.9G、`ode/`（欢乐颂）1.7G、`gnt/` 1.2G、`hks/`（愛·回家）840M，另有 friends、seinfeld、silicon-valley、desperate-housewives、club-de-cuervos、la-casa-de-las-flores、lupin、nigeru 等较小目录、`briefs/`（3.1M）及顶层日志/脚本 |
  | `invitee-admin-logs/` | 572K | 30 | 受邀人管理开发的 brief、审查记录与日志（小型文本已另存于本目录） |
  | `pr11-logs/` | 40K | 8 | PR #11 测试/审查日志 |
  | `research/` | 108K | 5 | 调研记录（含未入库的 `multilang-2026-11-28.md`） |
  | `shots/` | 996K | 6 | 截图 PNG ×6 |
  | `tutorial/download.html` | 12K | 1 | 下载教程页 |
  | `NOTES.md` 及顶层脚本/日志 | — | — | `NOTES.md`、`clip_worker*.sh`、`dl_audio*.sh`、`run_all.sh`、`finalize*.sh`、`whisper_*.py`、`llm_test.py`、部署日志等 |

  恢复方法：把 115 个分卷、`MANIFEST-90m.txt`、`SHA256SUMS-90m.txt` 下载到同一目录，然后执行：

  ```bash
  sha256sum -c SHA256SUMS-90m.txt
  cat tvshows-work-20261219.tar.part-* | sha256sum    # 应为 4c3f8d65c2b25dfec13963b30229278cad634e2149daca79318937979260e3d5
  cat tvshows-work-20261219.tar.part-* | tar -xf - -C /workspace    # 重建 /workspace/tvshows-work
  ```
