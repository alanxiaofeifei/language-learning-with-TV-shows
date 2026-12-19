# 委派：独立代码审查（只读）

## 任务目标
独立审查 GitHub PR #11（https://github.com/alanxiaofeifei/language-learning-with-TV-shows/pull/11）：从配置和文档中退役已删除的 tv-preview Worker / 自定义域。工作目录即为该仓库的 `chore/retire-cf-instances-20261129` 工作树，相对 `main`（`fdeb82a`）的完整 diff 用 `git diff fdeb82a..HEAD`。当前 HEAD 为 `06a2921c98e973373a9b3c56752a08146765f703`。这是一次独立审查：不要假设此前任何结论正确或已覆盖，请自己读完整改动。

## 需求（审查依据）
- tv-preview Worker `language-learning-with-tv-shows-preview` 和自定义域 tv-preview.alanzhu.dev 已在 2026-11-29（UTC+7）经 Alan 同意删除。本 PR 应从配置和文档中清掉该预览环境，避免被重新部署。
- 生产配置不得被改坏：`wrangler.jsonc` 的生产 `name`、`routes`（`tv.alanzhu.dev`）、`vars`（`ACCESS_TEAM_DOMAIN`、`ACCESS_AUD`）、`workers_dev`/`preview_urls`、assets 绑定等应与 main 上的生产配置一致，只删除 `env.preview`。
- 文档（AGENTS.md、README.md、docs/STATUS.md）应反映「没有预览环境、本地用 wrangler dev 测试、生产按需 `npx wrangler deploy`」。不得再指示 `wrangler deploy --env preview` 或把预览站写成仍在线。
- 不得把密钥、token、受邀人真实邮箱写入仓库或审查输出。
- 不得意外扩大 Access、打开 `workers_dev`/`preview_urls`、改生产路由或 AUD。
- 历史记录（例如已完成部署的旧 STATUS 条目）可以保留，但不得把已删除的预览环境写得像仍在运行。
- 本 PR 范围是文档和配置清理，不改运行时代码。评估：合入后是否必须立刻部署生产；若 wrangler 生产段未变，部署不是必须的。

## 允许 / 禁止
只读：可读文件、`git diff/log/show`、运行 `npm test` 与 `bash scripts/check-no-private.sh`。禁止修改任何文件、提交、推送、部署、联网调用 Cloudflare 或 GitHub、创建/提交 PR review。不要输出任何真实邮箱或密钥。

## 返回
按严重度（blocker / major / minor / nit）列出问题：文件:行号、问题、为何有害、具体修改建议；列出核对通过的关键项；明确说明 wrangler 生产配置是否相对 main 保持不变，以及是否必须部署才能让这次清理生效。最后给结论 approve / request-changes。实事求是，没发现问题就说没有，不要凑数。把完整审查报告写在标准输出（不要写仓库内文件）。
